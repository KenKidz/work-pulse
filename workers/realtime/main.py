import asyncio
import signal

from aiokafka import AIOKafkaConsumer

from app.config import get_settings
from app.infrastructure.redis import RedisPresencePublisher, dispose_redis, get_redis
from app.shared.boot import validate_boot_configuration
from app.shared.logging import configure_logging, get_logger
from app.shared.telemetry import (
    configure_telemetry,
    flush_worker_telemetry,
    start_worker_metrics_server,
)
from workers.realtime.consumer import RealtimeConsumer

_log = get_logger("realtime.main")


async def _run() -> None:
    settings = get_settings()
    configure_logging(settings.environment)
    configure_telemetry(settings)

    source = AIOKafkaConsumer(
        settings.kafka_events_topic,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=settings.realtime_consumer_group,
        auto_offset_reset="latest",
        enable_auto_commit=False,
    )
    consumer = RealtimeConsumer(
        source,
        RedisPresencePublisher(get_redis()),
        poll_seconds=settings.realtime_poll_seconds,
        backoff_base=settings.realtime_backoff_base_seconds,
        backoff_max=settings.realtime_backoff_max_seconds,
    )

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, consumer.stop)

    await source.start()
    metrics_server = start_worker_metrics_server(settings.realtime_metrics_port)
    run_task = asyncio.create_task(consumer.run())
    started_task = asyncio.create_task(consumer.started.wait())
    try:
        await asyncio.wait(
            {run_task, started_task}, return_when=asyncio.FIRST_COMPLETED
        )
        if consumer.started.is_set():
            _log.info(
                "realtime_consumer_started",
                bootstrap_servers=settings.kafka_bootstrap_servers,
                topic=settings.kafka_events_topic,
                group_id=settings.realtime_consumer_group,
            )
        await run_task
    finally:
        started_task.cancel()
        if metrics_server is not None:
            metrics_server.stop()
        await source.stop()
        await dispose_redis()
        flush_worker_telemetry()
        _log.info("realtime_consumer_stopped")


def main() -> None:
    validate_boot_configuration()
    asyncio.run(_run())


if __name__ == "__main__":
    main()
