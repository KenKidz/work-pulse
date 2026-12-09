import asyncio
import signal
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from aiokafka import AIOKafkaConsumer

from app.config import get_settings
from app.domains.notifications.service import NotificationService
from app.infrastructure.notifications.resend_email import ResendEmailSender
from app.infrastructure.notifications.slack_web import SlackWebSender
from app.infrastructure.postgres.engine import dispose_engine, get_session_factory
from app.infrastructure.postgres.recipient_directory import PostgresRecipientDirectory
from app.infrastructure.postgres.repositories.notifications import (
    PostgresNotificationRepository,
)
from app.shared.boot import validate_boot_configuration
from app.shared.circuit_breaker import CircuitBreaker
from app.shared.logging import configure_logging, get_logger
from app.shared.telemetry import (
    configure_telemetry,
    flush_worker_telemetry,
    start_worker_metrics_server,
)
from workers.notifications.consumer import NotificationsConsumer, NotificationUnit

_log = get_logger("notifications.main")


async def _run() -> None:
    settings = get_settings()
    configure_logging(settings.environment)
    configure_telemetry(settings)

    session_factory = get_session_factory()
    email_sender = ResendEmailSender(
        api_key=settings.resend_api_key,
        from_address=settings.resend_from_address,
        breaker=CircuitBreaker.from_settings("resend", settings),
    )
    slack_sender = SlackWebSender(
        bot_token=settings.slack_bot_token,
        channel_id=settings.slack_channel_id,
        breaker=CircuitBreaker.from_settings("slack", settings),
    )

    @asynccontextmanager
    async def unit() -> AsyncIterator[NotificationUnit]:
        async with session_factory() as session:
            yield NotificationUnit(
                directory=PostgresRecipientDirectory(session),
                service=NotificationService(
                    repo=PostgresNotificationRepository(session),
                    email_sender=email_sender,
                    slack_sender=slack_sender,
                    commit=session.commit,
                    max_attempts=settings.notifications_send_max_attempts,
                    backoff_base_seconds=(
                        settings.notifications_send_backoff_base_seconds
                    ),
                ),
            )

    source = AIOKafkaConsumer(
        settings.kafka_events_topic,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=settings.notifications_consumer_group,
        auto_offset_reset="latest",
        enable_auto_commit=False,
    )
    consumer = NotificationsConsumer(
        source,
        unit,
        poll_seconds=settings.notifications_poll_seconds,
        backoff_base=settings.notifications_backoff_base_seconds,
        backoff_max=settings.notifications_backoff_max_seconds,
    )

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, consumer.stop)

    await source.start()
    metrics_server = start_worker_metrics_server(settings.notifications_metrics_port)
    run_task = asyncio.create_task(consumer.run())
    started_task = asyncio.create_task(consumer.started.wait())
    try:
        await asyncio.wait(
            {run_task, started_task}, return_when=asyncio.FIRST_COMPLETED
        )
        if consumer.started.is_set():
            _log.info(
                "notifications_consumer_started",
                bootstrap_servers=settings.kafka_bootstrap_servers,
                topic=settings.kafka_events_topic,
                group_id=settings.notifications_consumer_group,
            )
        await run_task
    finally:
        started_task.cancel()
        if metrics_server is not None:
            metrics_server.stop()
        await source.stop()
        await dispose_engine()
        flush_worker_telemetry()
        _log.info("notifications_consumer_stopped")


def main() -> None:
    validate_boot_configuration()
    asyncio.run(_run())


if __name__ == "__main__":
    main()
