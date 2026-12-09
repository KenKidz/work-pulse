from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel

from app.domains.notifications.models import Notification, NotificationKind
from app.shared.pagination import Page


@dataclass(frozen=True, slots=True)
class NotificationContent:
    subject_employee_id: UUID
    leave_type_code: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    days: int | None = None
    workday: date | None = None
    minutes_late: int | None = None
    decided_by: UUID | None = None


@dataclass(frozen=True, slots=True)
class NotificationIntent:
    kind: NotificationKind
    tenant_id: UUID
    event_id: str
    event_type: str
    recipient_employee_id: UUID
    content: NotificationContent


@dataclass(frozen=True, slots=True)
class SubjectFacts:
    display_name: str
    manager_id: UUID | None


@dataclass(frozen=True, slots=True)
class Recipient:
    employee_id: UUID
    user_id: UUID
    display_name: str
    account_address: str


class NotificationItem(BaseModel):
    id: UUID
    tenant_id: UUID
    kind: NotificationKind
    subject: str
    body: str
    created_at: datetime
    read_at: datetime | None = None

    @classmethod
    def from_notification(cls, notification: Notification) -> "NotificationItem":
        return cls(
            id=notification.id,
            tenant_id=notification.tenant_id,
            kind=notification.kind,
            subject=notification.subject,
            body=notification.body,
            created_at=notification.created_at,
            read_at=notification.read_at,
        )


class NotificationListPage(BaseModel):
    items: list[NotificationItem]
    page: Page


class NotificationUnreadCount(BaseModel):
    unread_count: int
