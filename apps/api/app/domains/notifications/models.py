from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class NotificationKind(StrEnum):
    LEAVE_REQUESTED = "leave_requested"
    LEAVE_APPROVED = "leave_approved"
    LEAVE_REJECTED = "leave_rejected"
    LEAVE_WITHDRAWN = "leave_withdrawn"
    ATTENDANCE_LATE = "attendance_late"


class DeliveryChannel(StrEnum):
    EMAIL = "email"
    SLACK = "slack"


class DeliveryStatus(StrEnum):
    PENDING = "pending"
    SENT = "sent"
    SKIPPED = "skipped"
    FAILED = "failed"


TERMINAL_DELIVERY_STATUSES = frozenset(
    {DeliveryStatus.SENT, DeliveryStatus.SKIPPED, DeliveryStatus.FAILED}
)

SKIP_NOT_CONFIGURED = "not_configured"
"""`last_error` value for a skipped delivery whose channel has no credentials.

A skip is not a provider error (no send was attempted), but the delivery table
has no separate reason column (ADR 0015); the stable code is stored here so
dev inspection can tell "unconfigured" from "failed".
"""


@dataclass(frozen=True, slots=True)
class RenderedMessage:
    subject: str
    body: str


@dataclass(frozen=True, slots=True)
class Notification:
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
    read_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class NotificationDelivery:
    id: UUID
    tenant_id: UUID
    notification_id: UUID
    channel: DeliveryChannel
    status: DeliveryStatus
    attempts: int
    last_error: str | None
    sent_at: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class DeliveryOutcome:
    channel: DeliveryChannel
    status: DeliveryStatus
    attempts: int
    last_error: str | None = None


@dataclass(frozen=True, slots=True)
class DeliverySummary:
    notification_id: UUID
    created: bool
    deliveries: tuple[DeliveryOutcome, ...]

    @property
    def terminal(self) -> bool:
        return all(
            delivery.status in TERMINAL_DELIVERY_STATUSES
            for delivery in self.deliveries
        )
