import asyncio
from collections.abc import Awaitable, Callable
from datetime import datetime
from uuid import UUID

from uuid_utils.compat import uuid7

from app.domains.notifications.exceptions import (
    NotConfiguredError,
    NotificationNotFoundError,
)
from app.domains.notifications.models import (
    SKIP_NOT_CONFIGURED,
    DeliveryChannel,
    DeliveryOutcome,
    DeliveryStatus,
    DeliverySummary,
    Notification,
    NotificationDelivery,
    RenderedMessage,
)
from app.domains.notifications.policies import ensure_own
from app.domains.notifications.ports import EmailSender, SlackSender
from app.domains.notifications.repository import (
    NewDelivery,
    NewNotification,
    NotificationRepository,
)
from app.domains.notifications.schemas import (
    NotificationIntent,
    NotificationItem,
    NotificationListPage,
    Recipient,
)
from app.shared.identity import Identity
from app.shared.pagination import PageParams
from app.shared.redaction import redaction_needles, safe_error_text

DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_BACKOFF_BASE_SECONDS = 0.5

_MAX_BACKOFF_EXPONENT = 32


async def _default_sleep(seconds: float) -> None:
    await asyncio.sleep(seconds)


class NotificationService:
    def __init__(
        self,
        repo: NotificationRepository,
        email_sender: EmailSender,
        slack_sender: SlackSender,
        *,
        commit: Callable[[], Awaitable[None]],
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
        backoff_base_seconds: float = DEFAULT_BACKOFF_BASE_SECONDS,
        sleep: Callable[[float], Awaitable[None]] = _default_sleep,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if backoff_base_seconds < 0:
            raise ValueError("backoff_base_seconds must be >= 0")
        self._repo = repo
        self._email_sender = email_sender
        self._slack_sender = slack_sender
        self._commit = commit
        self._max_attempts = max_attempts
        self._backoff_base_seconds = backoff_base_seconds
        self._sleep = sleep

    async def handle(
        self,
        intent: NotificationIntent,
        recipient: Recipient,
        message: RenderedMessage,
        now: datetime,
    ) -> DeliverySummary:
        if recipient.employee_id != intent.recipient_employee_id:
            raise ValueError("recipient does not match the notification intent")

        notification, created = await self._repo.get_or_create(
            NewNotification(
                id=uuid7(),
                tenant_id=intent.tenant_id,
                event_id=intent.event_id,
                event_type=intent.event_type,
                kind=intent.kind,
                recipient_employee_id=intent.recipient_employee_id,
                recipient_user_id=recipient.user_id,
                subject=message.subject,
                body=message.body,
                created_at=now,
            )
        )
        deliveries = await self._deliveries(notification, now)

        await self._commit()

        delivered = RenderedMessage(
            subject=notification.subject, body=notification.body
        )

        outcomes: list[DeliveryOutcome] = []
        for delivery in sorted(deliveries, key=lambda row: row.channel.value):
            if delivery.status is not DeliveryStatus.PENDING:
                outcomes.append(_outcome(delivery))
                continue
            outcome = await self._deliver(delivery, recipient, delivered, now=now)
            await self._commit()
            outcomes.append(outcome)
        return DeliverySummary(
            notification_id=notification.id,
            created=created,
            deliveries=tuple(outcomes),
        )

    async def _deliveries(
        self, notification: Notification, now: datetime
    ) -> list[NotificationDelivery]:
        rows = list(
            await self._repo.list_deliveries(notification.tenant_id, notification.id)
        )
        known = {row.channel for row in rows}
        for channel in DeliveryChannel:
            if channel in known:
                continue
            rows.append(
                await self._repo.add_delivery(
                    NewDelivery(
                        id=uuid7(),
                        tenant_id=notification.tenant_id,
                        notification_id=notification.id,
                        channel=channel,
                        created_at=now,
                    )
                )
            )
        return rows

    async def _deliver(
        self,
        delivery: NotificationDelivery,
        recipient: Recipient,
        message: RenderedMessage,
        *,
        now: datetime,
    ) -> DeliveryOutcome:
        attempts = delivery.attempts
        last_error: str | None = None
        while attempts < self._max_attempts:
            try:
                await self._send(delivery, recipient, message)
            except NotConfiguredError:
                updated = await self._record(
                    delivery,
                    status=DeliveryStatus.SKIPPED,
                    attempts=attempts,
                    last_error=SKIP_NOT_CONFIGURED,
                    sent_at=None,
                    now=now,
                )
                return _outcome(updated)
            except Exception as exc:
                attempts += 1
                last_error = _safe_error(exc, message, recipient)
                if attempts >= self._max_attempts:
                    break
                await self._sleep(self._backoff_seconds(attempts))
                continue

            attempts += 1
            updated = await self._record(
                delivery,
                status=DeliveryStatus.SENT,
                attempts=attempts,
                last_error=None,
                sent_at=now,
                now=now,
            )
            return _outcome(updated)

        updated = await self._record(
            delivery,
            status=DeliveryStatus.FAILED,
            attempts=attempts,
            last_error=last_error if last_error is not None else delivery.last_error,
            sent_at=None,
            now=now,
        )
        return _outcome(updated)

    async def _send(
        self,
        delivery: NotificationDelivery,
        recipient: Recipient,
        message: RenderedMessage,
    ) -> None:
        if delivery.channel is DeliveryChannel.EMAIL:
            await self._email_sender.send(
                recipient=recipient,
                message=message,
                idempotency_key=delivery.id,
            )
        elif delivery.channel is DeliveryChannel.SLACK:
            await self._slack_sender.send(recipient=recipient, message=message)
        else:  # pragma: no cover — the enum has exactly two values
            raise ValueError(f"unsupported delivery channel: {delivery.channel}")

    async def _record(
        self,
        delivery: NotificationDelivery,
        *,
        status: DeliveryStatus,
        attempts: int,
        last_error: str | None,
        sent_at: datetime | None,
        now: datetime,
    ) -> NotificationDelivery:
        return await self._repo.set_delivery_status(
            delivery.tenant_id,
            delivery.id,
            status=status,
            attempts=attempts,
            last_error=last_error,
            sent_at=sent_at,
            updated_at=now,
        )

    def _backoff_seconds(self, attempts: int) -> float:
        exponent = min(attempts - 1, _MAX_BACKOFF_EXPONENT)
        return self._backoff_base_seconds * 2**exponent


class NotificationInboxService:
    def __init__(self, repo: NotificationRepository) -> None:
        self._repo = repo

    async def list(self, identity: Identity, page: PageParams) -> NotificationListPage:
        employee_id = identity.employee_id
        if employee_id is None:
            return NotificationListPage(items=[], page=page.make_page(0))
        rows, total = await self._repo.list_for_recipient(
            identity.tenant_id, employee_id, page
        )
        return NotificationListPage(
            items=[NotificationItem.from_notification(row) for row in rows],
            page=page.make_page(total),
        )

    async def unread_count(self, identity: Identity) -> int:
        if identity.employee_id is None:
            return 0
        return await self._repo.count_unread(identity.tenant_id, identity.employee_id)

    async def mark_read(
        self, identity: Identity, notification_id: UUID, now: datetime
    ) -> None:
        notification = await self._repo.get(identity.tenant_id, notification_id)
        if notification is None:
            raise NotificationNotFoundError()
        ensure_own(identity, notification)
        await self._repo.mark_read(identity.tenant_id, notification_id, read_at=now)

    async def mark_all_read(self, identity: Identity, now: datetime) -> int:
        if identity.employee_id is None:
            return 0
        return await self._repo.mark_all_read(
            identity.tenant_id, identity.employee_id, read_at=now
        )


def _outcome(delivery: NotificationDelivery) -> DeliveryOutcome:
    return DeliveryOutcome(
        channel=delivery.channel,
        status=delivery.status,
        attempts=delivery.attempts,
        last_error=delivery.last_error,
    )


def _safe_error(
    exc: BaseException, message: RenderedMessage, recipient: Recipient
) -> str:
    return safe_error_text(
        exc,
        redaction_needles(
            (
                message.subject,
                message.body,
                recipient.display_name,
                recipient.account_address,
            )
        ),
    )
