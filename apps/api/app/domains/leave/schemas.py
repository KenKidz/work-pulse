from datetime import date, datetime
from enum import StrEnum
from typing import Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    computed_field,
    field_validator,
    model_validator,
)

from app.shared.pagination import Page


class LeaveRequestStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class LeaveTypeCode(StrEnum):
    ANNUAL = "annual"
    SICK = "sick"
    UNPAID = "unpaid"


class LeaveType(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: LeaveTypeCode
    name: str
    counts_against_balance: bool


class LeaveRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    employee_id: UUID
    leave_type_id: UUID
    leave_type_code: LeaveTypeCode
    start_date: date
    end_date: date
    days: int
    status: LeaveRequestStatus
    reason: str | None = None
    decision_note: str | None = None
    decided_by: UUID | None = None
    decided_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class LeaveBalance(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tenant_id: UUID
    employee_id: UUID
    leave_type_id: UUID
    year: int
    entitlement_days: int
    used_days: int

    @computed_field  # type: ignore[prop-decorator]
    @property
    def remaining_days(self) -> int:
        return self.entitlement_days - self.used_days


def _strip_optional_str(value: object) -> object:
    if not isinstance(value, str):
        return value
    stripped = value.strip()
    return stripped or None


class LeaveRequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    leave_type_id: UUID
    start_date: date
    end_date: date
    reason: str | None = Field(default=None, min_length=1, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def _trim_reason(cls, value: object) -> object:
        return _strip_optional_str(value)

    @model_validator(mode="after")
    def _dates_ordered(self) -> Self:
        if self.end_date < self.start_date:
            raise ValueError("end_date must not be before start_date")
        return self


class LeaveDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision_note: str | None = Field(default=None, min_length=1, max_length=500)

    @field_validator("decision_note", mode="before")
    @classmethod
    def _trim_note(cls, value: object) -> object:
        return _strip_optional_str(value)


class LeaveRequestListPage(BaseModel):
    items: list[LeaveRequest]
    page: Page


LeaveTypeList = list[LeaveType]
LeaveBalanceList = list[LeaveBalance]
