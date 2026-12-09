from datetime import date, datetime
from enum import StrEnum
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.shared.pagination import Page


def _strip_required_str(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


def _strip_optional_str(value: object) -> object:
    if not isinstance(value, str):
        return value
    stripped = value.strip()
    return stripped or None


def _normalize_email(value: object) -> object:
    return value.strip().lower() if isinstance(value, str) else value


def _validate_email_format(value: str) -> str:
    if any(ch.isspace() for ch in value):
        raise ValueError("email must not contain whitespace")
    local, sep, domain = value.partition("@")
    if not sep or not local or not domain or "@" in domain or "." not in domain:
        raise ValueError("invalid email format")
    return value


class EmploymentType(StrEnum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    INTERN = "intern"


class EmployeeStatus(StrEnum):
    ACTIVE = "active"
    ON_LEAVE = "on_leave"
    TERMINATED = "terminated"


class Employment(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    employee_id: UUID
    department_id: UUID
    position_id: UUID
    location_id: UUID
    employment_type: EmploymentType
    effective_from: date
    effective_to: date | None = None
    created_at: datetime


class Employee(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    employee_code: str
    first_name: str
    last_name: str
    email: str
    phone: str | None = None
    department_id: UUID
    position_id: UUID
    location_id: UUID
    manager_id: UUID | None = None
    employment_type: EmploymentType
    status: EmployeeStatus
    hired_at: date
    terminated_at: date | None = None
    created_at: datetime
    updated_at: datetime


class EmployeeSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_code: str
    first_name: str
    last_name: str
    email: str
    department_id: UUID
    position_id: UUID
    location_id: UUID
    manager_id: UUID | None = None
    employment_type: EmploymentType
    status: EmployeeStatus
    hired_at: date
    terminated_at: date | None = None


class EmployeeDetail(Employee):
    current_employment: Employment | None = None
    employments: list[Employment]


class CreateEmployee(BaseModel):
    first_name: str = Field(min_length=1, max_length=200)
    last_name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=320)
    phone: str | None = Field(default=None, max_length=50)
    department_id: UUID
    position_id: UUID
    location_id: UUID
    manager_id: UUID | None = None
    employment_type: EmploymentType
    hired_at: date
    employee_code: str | None = Field(default=None, min_length=1, max_length=50)

    @field_validator("first_name", "last_name", "employee_code", mode="before")
    @classmethod
    def _strip_required(cls, value: object) -> object:
        return _strip_required_str(value)

    @field_validator("phone", mode="before")
    @classmethod
    def _strip_phone(cls, value: object) -> object:
        return _strip_optional_str(value)

    @field_validator("email", mode="before")
    @classmethod
    def _normalize_email_input(cls, value: object) -> object:
        return _normalize_email(value)

    @field_validator("email", mode="after")
    @classmethod
    def _check_email(cls, value: str) -> str:
        return _validate_email_format(value)


class UpdateEmployee(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=200)
    last_name: str | None = Field(default=None, min_length=1, max_length=200)
    email: str | None = Field(default=None, min_length=3, max_length=320)
    phone: str | None = Field(default=None, max_length=50)

    @field_validator("first_name", "last_name", mode="before")
    @classmethod
    def _strip_required(cls, value: object) -> object:
        return _strip_required_str(value)

    @field_validator("phone", mode="before")
    @classmethod
    def _strip_phone(cls, value: object) -> object:
        return _strip_optional_str(value)

    @field_validator("email", mode="before")
    @classmethod
    def _normalize_email_input(cls, value: object) -> object:
        return _normalize_email(value)

    @field_validator("email", mode="after")
    @classmethod
    def _check_email(cls, value: str | None) -> str | None:
        return None if value is None else _validate_email_format(value)

    @model_validator(mode="after")
    def _reject_explicit_null_required(self) -> Self:
        for field in ("first_name", "last_name", "email"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} must not be null")
        return self


class TransferRequest(BaseModel):
    department_id: UUID
    position_id: UUID | None = None
    location_id: UUID | None = None
    manager_id: UUID | None = None
    effective_from: date
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def _strip_reason(cls, value: object) -> object:
        return _strip_optional_str(value)

    @model_validator(mode="after")
    def _reject_explicit_null_assignment(self) -> Self:
        for field in ("position_id", "location_id"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} must not be null")
        return self


class TerminationRequest(BaseModel):
    effective_date: date
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def _strip_reason(cls, value: object) -> object:
        return _strip_required_str(value)


class EmployeeListPage(BaseModel):
    items: list[EmployeeSummary]
    page: Page


EmploymentList = list[Employment]
