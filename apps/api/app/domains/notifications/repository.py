from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.domains.notifications.models import (
    DeliveryChannel,
    DeliveryStatus,
    Notification,
    NotificationDelivery,
    NotificationKind,
)
from app.shared.pagination import PageParams


@dataclass(frozen=True, slots=True)
class NewNotification:
    id: UUID
    tenant_id: UUID
    event_id: str
    event_type: str
    kind: NotificationKind
    recipient_employee_id: UUID
    recipient_user_id: UUID
    subject: str
    body: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class NewDelivery:
    id: UUID
    tenant_id: UUID
    notification_id: UUID
    channel: DeliveryChannel
    created_at: datetime


class NotificationRepository(Protocol):
    async def get_or_create(
        self, notification: NewNotification
    ) -> tuple[Notification, bool]: ...

    async def add_delivery(self, delivery: NewDelivery) -> NotificationDelivery: ...

    async def list_deliveries(
        self, tenant_id: UUID, notification_id: UUID
    ) -> Sequence[NotificationDelivery]: ...

    async def set_delivery_status(
        self,
        tenant_id: UUID,
        delivery_id: UUID,
        *,
        status: DeliveryStatus,
        attempts: int,
        last_error: str | None,
        sent_at: datetime | None,
        updated_at: datetime,
    ) -> NotificationDelivery: ...

    async def list_for_recipient(
        self,
        tenant_id: UUID,
        recipient_employee_id: UUID,
        page: PageParams,
    ) -> tuple[Sequence[Notification], int]: ...

    async def count_unread(
        self, tenant_id: UUID, recipient_employee_id: UUID
    ) -> int: ...

    async def get(
        self, tenant_id: UUID, notification_id: UUID
    ) -> Notification | None: ...

    async def mark_read(
        self, tenant_id: UUID, notification_id: UUID, *, read_at: datetime
    ) -> bool: ...

    async def mark_all_read(
        self,
        tenant_id: UUID,
        recipient_employee_id: UUID,
        *,
        read_at: datetime,
    ) -> int: ...
