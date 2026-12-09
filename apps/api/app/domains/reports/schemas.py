import calendar
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, ClassVar, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    PrivateAttr,
    WithJsonSchema,
    model_validator,
)

OVERTIME_STATUSES = (
    "requested",
    "manager_approved",
    "hr_verified",
    "rejected",
    "withdrawn",
)

SENIORITY_BANDS = ("lt_1y", "1_3y", "3_5y", "5y_plus")

UNKNOWN_SENIORITY_BAND = "unknown"

SENIORITY_BAND_LABELS: dict[str, str] = {
    "lt_1y": "< 1 year",
    "1_3y": "1–<3 years",
    "3_5y": "3–<5 years",
    "5y_plus": "5+ years",
    "unknown": "Unknown",
}

GROUP_BY_DIMENSIONS = ("department", "location", "position", "seniority")
LEAVE_GROUP_BY_DIMENSIONS = (*GROUP_BY_DIMENSIONS, "leave_type")

REPORT_INTERVALS = ("day", "week", "month", "total")
UNKNOWN_GROUP_KEY = "unknown"


@dataclass(frozen=True, slots=True)
class EmployeeRow:
    tenant_id: UUID
    employee_id: UUID
    hired_at: date | None = None
    terminated_at: date | None = None


@dataclass(frozen=True, slots=True)
class AssignmentRow:
    tenant_id: UUID
    employee_id: UUID
    effective_from: date
    effective_to: date | None = None
    department_id: UUID | None = None
    position_id: UUID | None = None
    location_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class OvertimeFact:
    tenant_id: UUID
    overtime_id: UUID
    employee_id: UUID
    work_date: date
    hours: Decimal
    status: str
    department_id: UUID | None = None
    position_id: UUID | None = None
    location_id: UUID | None = None
    hired_at: date | None = None


@dataclass(frozen=True, slots=True)
class AttendanceFact:
    tenant_id: UUID
    attendance_id: UUID
    employee_id: UUID
    workday: date
    duration_minutes: int | None
    late: bool
    minutes_late: int | None = None
    department_id: UUID | None = None
    position_id: UUID | None = None
    location_id: UUID | None = None
    hired_at: date | None = None


@dataclass(frozen=True, slots=True)
class LeaveFact:
    tenant_id: UUID
    leave_request_id: UUID
    employee_id: UUID
    start_date: date
    leave_type_code: str
    approved_day_count: int
    department_id: UUID | None = None
    position_id: UUID | None = None
    location_id: UUID | None = None
    hired_at: date | None = None


@dataclass(frozen=True, slots=True)
class ReportQuery:
    tenant_id: UUID
    start: date
    end: date
    interval: str
    group_by: tuple[str, ...]
    department_id: UUID | None = None
    location_id: UUID | None = None
    position_id: UUID | None = None
    employee_scope: tuple[UUID, ...] | None = None


@dataclass(frozen=True, slots=True)
class OvertimeAggregateRow:
    bucket: date | None
    keys: tuple[str, ...]
    verified_hours: Decimal
    verified_request_count: int
    verified_day_count: int
    active_employee_count: int


@dataclass(frozen=True, slots=True)
class AttendanceAggregateRow:
    bucket: date | None
    keys: tuple[str, ...]
    checkin_count: int
    worked_day_count: int
    worked_minutes: int
    late_count: int
    minutes_late_total: int


@dataclass(frozen=True, slots=True)
class LeaveAggregateRow:
    bucket: date | None
    keys: tuple[str, ...]
    approved_day_count: int
    approved_request_count: int


@dataclass(frozen=True, slots=True)
class HeadcountAggregateRow:
    bucket: date | None
    keys: tuple[str, ...]
    headcount: int
    joiners: int
    leavers: int


class ReportDimension(StrEnum):
    DEPARTMENT = "department"
    LOCATION = "location"
    POSITION = "position"
    SENIORITY = "seniority"
    LEAVE_TYPE = "leave_type"


class ReportInterval(StrEnum):
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    TOTAL = "total"


def _decimal_string(value: Decimal) -> str:
    return str(value)


ReportDecimal = Annotated[
    Decimal,
    PlainSerializer(_decimal_string, return_type=str, when_used="json"),
    WithJsonSchema({"type": "string"}),
]


def add_months(value: date, months: int) -> date:
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def parse_group_by(value: str) -> tuple[str, ...]:
    parts = tuple(part.strip() for part in value.split(","))
    if not parts or any(not part for part in parts):
        raise ValueError("group_by must list 1 to 3 dimensions")
    if len(parts) > 3:
        raise ValueError("group_by accepts at most 3 dimensions")
    if len(set(parts)) != len(parts):
        raise ValueError("group_by dimensions must be distinct")
    if not set(parts).issubset(LEAVE_GROUP_BY_DIMENSIONS):
        raise ValueError("group_by contains an unknown dimension")
    return parts


class ReportQueryParams(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    allowed_dimensions: ClassVar[frozenset[str]] = frozenset(GROUP_BY_DIMENSIONS)

    start: date = Field(alias="from")
    end: date = Field(alias="to")
    group_by: str = "department"
    interval: ReportInterval = ReportInterval.MONTH
    department_id: UUID | None = None
    location_id: UUID | None = None
    position_id: UUID | None = None

    _dimensions: tuple[str, ...] = PrivateAttr(default=())

    @model_validator(mode="after")
    def _validate_range_and_grouping(self) -> Self:
        if self.start > self.end:
            raise ValueError("'from' must be on or before 'to'")
        if self.end > add_months(self.start, 24):
            raise ValueError("the report range cannot exceed 24 months")
        dimensions = parse_group_by(self.group_by)
        if not set(dimensions).issubset(type(self).allowed_dimensions):
            raise ValueError("group_by contains a dimension unsupported by this report")
        self._dimensions = dimensions
        return self

    @property
    def dimensions(self) -> tuple[str, ...]:
        return self._dimensions


class LeaveReportParams(ReportQueryParams):
    allowed_dimensions: ClassVar[frozenset[str]] = frozenset(LEAVE_GROUP_BY_DIMENSIONS)


class ReportGroup(BaseModel):
    dimension: ReportDimension
    key: str
    label: str


class OvertimeReportRow(BaseModel):
    bucket: date | None
    groups: list[ReportGroup]
    verified_hours: ReportDecimal
    verified_request_count: int
    verified_day_count: int
    active_employee_count: int
    hours_per_employee: ReportDecimal


class AttendanceReportRow(BaseModel):
    bucket: date | None
    groups: list[ReportGroup]
    checkin_count: int
    worked_day_count: int
    worked_minutes: int
    late_count: int
    late_rate: ReportDecimal
    avg_minutes_late: ReportDecimal


class LeaveReportRow(BaseModel):
    bucket: date | None
    groups: list[ReportGroup]
    approved_day_count: int
    approved_request_count: int


class HeadcountReportRow(BaseModel):
    bucket: date | None
    groups: list[ReportGroup]
    headcount: int
    joiners: int
    leavers: int


class _ReportEnvelope(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    start: date = Field(alias="from")
    end: date = Field(alias="to")
    group_by: list[ReportDimension]
    interval: ReportInterval


class OvertimeReport(_ReportEnvelope):
    rows: list[OvertimeReportRow]


class AttendanceReport(_ReportEnvelope):
    rows: list[AttendanceReportRow]


class LeaveReport(_ReportEnvelope):
    rows: list[LeaveReportRow]


class HeadcountReport(_ReportEnvelope):
    rows: list[HeadcountReportRow]
