from collections.abc import AsyncIterator
from datetime import date, datetime
from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel

PresenceStatus = Literal["present", "remote", "checked_out", "on_leave"]
PresenceReason = Literal["checked_in", "checked_out", "leave_approved"]


class PresenceFact(BaseModel):
    tenant_id: UUID
    workday: date
    employee_id: UUID
    attendance_id: UUID | None = None
    status: PresenceStatus
    late: bool
    minutes_late: int | None
    since: datetime | None = None
    reason: PresenceReason
    occurred_at: datetime


class PresencePublisher(Protocol):
    async def publish(self, fact: PresenceFact) -> None: ...


class PresenceStreamError(Exception):
    pass


class PresenceStream(Protocol):
    def subscribe(self, tenant_id: UUID) -> AsyncIterator[PresenceFact]: ...
