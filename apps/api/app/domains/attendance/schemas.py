import re
from datetime import date, datetime, time
from enum import StrEnum
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from app.shared.pagination import Page

_HH_MM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class WorkMode(StrEnum):
    ONSITE = "onsite"
    REMOTE = "remote"


class BoardAction(StrEnum):
    CHECKED_IN = "checked_in"
    CHECKED_OUT = "checked_out"


PresenceStatus = Literal["present", "remote", "checked_out", "absent", "on_leave"]


def _strip_required_str(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


def _strip_optional_str(value: object) -> object:
    if not isinstance(value, str):
        return value
    stripped = value.strip()
    return stripped or None


def _require_hh_mm(value: Any) -> Any:
    if isinstance(value, str) and _HH_MM.fullmatch(value) is None:
        raise ValueError("must be HH:MM")
    return value


HHMM = Annotated[time, BeforeValidator(_require_hh_mm)]


class AttendanceRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    employee_id: UUID
    workday: date
    checked_in_at: datetime
    checked_out_at: datetime | None = None
    work_mode: WorkMode
    late: bool
    shift_id: UUID | None = None
    check_in_note: str | None = None
    check_out_note: str | None = None
    duration_minutes: int | None = None
    created_at: datetime


class BoardCounts(BaseModel):
    present: int
    remote: int
    late: int
    on_leave: int
    absent: int
    checked_out: int


class BoardActivity(BaseModel):
    occurred_at: datetime
    employee_id: UUID
    action: BoardAction


class Board(BaseModel):
    date: date
    counts: BoardCounts
    activity: list[BoardActivity]


class BoardPresenceRow(BaseModel):
    employee_id: UUID
    status: PresenceStatus
    late: bool
    minutes_late: int | None = None
    since: datetime | None = None
    attendance_id: UUID | None = None


class Shift(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    name: str
    start_time: time
    end_time: time
    grace_minutes: int
    location_id: UUID | None = None
    created_at: datetime
    updated_at: datetime

    @field_serializer("start_time", "end_time", when_used="json")
    def _serialize_hh_mm(self, value: time) -> str:
        return value.strftime("%H:%M")


class ShiftCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    start_time: HHMM
    end_time: HHMM
    grace_minutes: int = Field(ge=0, le=1440)
    location_id: UUID | None = None

    @field_validator("name", mode="before")
    @classmethod
    def _trim_name(cls, value: object) -> object:
        return _strip_required_str(value)


class ShiftUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    start_time: HHMM | None = None
    end_time: HHMM | None = None
    grace_minutes: int | None = Field(default=None, ge=0, le=1440)
    location_id: UUID | None = None

    @field_validator("name", mode="before")
    @classmethod
    def _trim_name(cls, value: object) -> object:
        return _strip_required_str(value)

    @model_validator(mode="after")
    def _reject_explicit_null_required(self) -> Self:
        for field in ("name", "start_time", "end_time", "grace_minutes"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} must not be null")
        return self


class CheckInRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    work_mode: str
    check_in_note: str | None = Field(default=None, min_length=1, max_length=500)

    @field_validator("check_in_note", mode="before")
    @classmethod
    def _trim_note(cls, value: object) -> object:
        return _strip_optional_str(value)


class CheckOutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    check_out_note: str | None = Field(default=None, min_length=1, max_length=500)

    @field_validator("check_out_note", mode="before")
    @classmethod
    def _trim_note(cls, value: object) -> object:
        return _strip_optional_str(value)


class AttendanceRecordListPage(BaseModel):
    items: list[AttendanceRecord]
    page: Page


ShiftList = list[Shift]
