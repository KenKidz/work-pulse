from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from app.shared.presence import PresenceReason

PresenceStatus = Literal["present", "remote", "checked_out", "absent", "on_leave"]

RealtimeActivityAction = Literal["checked_in", "checked_out"]


class PresenceRow(BaseModel):
    employee_id: UUID
    status: PresenceStatus
    late: bool
    minutes_late: int | None = None
    since: datetime | None = None
    attendance_id: UUID | None = None


class RealtimeBoardCounts(BaseModel):
    present: int
    remote: int
    late: int
    on_leave: int
    absent: int
    checked_out: int


class RealtimeActivityEntry(BaseModel):
    occurred_at: datetime
    employee_id: UUID
    action: RealtimeActivityAction


class RealtimeBoardSnapshot(BaseModel):
    date: date
    counts: RealtimeBoardCounts
    presence: list[PresenceRow]
    activity: list[RealtimeActivityEntry]


class RealtimeSnapshotFrame(RealtimeBoardSnapshot):
    type: Literal["snapshot"] = "snapshot"


class RealtimePresenceUpsertFrame(BaseModel):
    type: Literal["presence.upsert"] = "presence.upsert"
    date: date
    counts: RealtimeBoardCounts
    row: PresenceRow
    occurred_at: datetime
    reason: PresenceReason
