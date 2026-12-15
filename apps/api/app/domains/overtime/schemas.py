from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    WithJsonSchema,
    field_validator,
)

from app.shared.pagination import Page


def _json_number(value: Decimal) -> float:
    return float(value)


DecimalHours = Annotated[
    Decimal,
    PlainSerializer(_json_number, return_type=float, when_used="json"),
    WithJsonSchema({"type": "number"}),
]

OvertimeHoursInput = Annotated[
    Decimal,
    WithJsonSchema(
        {"type": "number", "exclusiveMinimum": 0, "maximum": 12},
    ),
]


class OvertimeRequestStatus(StrEnum):
    REQUESTED = "requested"
    MANAGER_APPROVED = "manager_approved"
    HR_VERIFIED = "hr_verified"
    INCLUDED_IN_PAYROLL = "included_in_payroll"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class OvertimeRejectedFrom(StrEnum):
    REQUESTED = "requested"
    MANAGER_APPROVED = "manager_approved"
    HR_VERIFIED = "hr_verified"


class OvertimeRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    employee_id: UUID
    work_date: date
    hours: DecimalHours
    status: OvertimeRequestStatus
    reason: str | None = None
    manager_note: str | None = None
    hr_note: str | None = None
    approved_by: UUID | None = None
    approved_at: datetime | None = None
    verified_by: UUID | None = None
    verified_at: datetime | None = None
    rejected_by: UUID | None = None
    rejected_at: datetime | None = None
    rejected_from: OvertimeRejectedFrom | None = None
    withdrawn_at: datetime | None = None
    included_in_run_id: UUID | None = None
    created_at: datetime
    updated_at: datetime


def _strip_optional_str(value: object) -> object:
    if not isinstance(value, str):
        return value
    stripped = value.strip()
    return stripped or None


class OvertimeRequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    work_date: date
    hours: OvertimeHoursInput = Field(
        gt=Decimal("0"),
        le=Decimal("12"),
        decimal_places=2,
    )
    reason: str | None = Field(default=None, min_length=1, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def _trim_reason(cls, value: object) -> object:
        return _strip_optional_str(value)


class OvertimeDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(default=None, min_length=1, max_length=500)

    @field_validator("note", mode="before")
    @classmethod
    def _trim_note(cls, value: object) -> object:
        return _strip_optional_str(value)


class OvertimeRequestListPage(BaseModel):
    items: list[OvertimeRequest]
    page: Page
