from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel

from app.domains.employees.schemas import EmployeeStatus
from app.domains.leave.schemas import (
    LeaveBalance,
    LeaveRequest,
    LeaveRequestStatus,
    LeaveType,
    LeaveTypeCode,
)
from app.shared.pagination import PageParams


@dataclass(frozen=True, slots=True)
class SeededLeaveType:
    code: LeaveTypeCode
    name: str
    counts_against_balance: bool
    default_entitlement_days: int


SEEDED_LEAVE_TYPES: tuple[SeededLeaveType, ...] = (
    SeededLeaveType(
        code=LeaveTypeCode.ANNUAL,
        name="Annual leave",
        counts_against_balance=True,
        default_entitlement_days=12,
    ),
    SeededLeaveType(
        code=LeaveTypeCode.SICK,
        name="Sick leave",
        counts_against_balance=True,
        default_entitlement_days=6,
    ),
    SeededLeaveType(
        code=LeaveTypeCode.UNPAID,
        name="Unpaid leave",
        counts_against_balance=False,
        default_entitlement_days=0,
    ),
)


@dataclass(frozen=True, slots=True)
class EmployeeFacts:
    id: UUID
    status: EmployeeStatus
    manager_id: UUID | None


class LeaveRequestFilters(BaseModel):
    employee_ids: Sequence[UUID] | None = None
    status: LeaveRequestStatus | None = None
    from_date: date | None = None
    to_date: date | None = None


class LeaveRepository(Protocol):
    async def ensure_leave_types(self, tenant_id: UUID) -> Sequence[LeaveType]: ...

    async def employee_facts(
        self, tenant_id: UUID, employee_id: UUID
    ) -> EmployeeFacts | None: ...

    async def lock_employee(self, tenant_id: UUID, employee_id: UUID) -> bool: ...

    async def visible_employee_ids(
        self, tenant_id: UUID, manager_id: UUID | None
    ) -> Sequence[UUID]: ...

    async def get_or_create_balance(
        self,
        tenant_id: UUID,
        employee_id: UUID,
        leave_type_id: UUID,
        year: int,
    ) -> LeaveBalance | None: ...

    async def find_overlapping(
        self,
        tenant_id: UUID,
        employee_id: UUID,
        start_date: date,
        end_date: date,
    ) -> Sequence[LeaveRequest]: ...

    async def add_request(
        self,
        tenant_id: UUID,
        request_id: UUID,
        *,
        employee_id: UUID,
        leave_type_id: UUID,
        start_date: date,
        end_date: date,
        days: int,
        reason: str | None,
    ) -> LeaveRequest: ...

    async def get_request(
        self, tenant_id: UUID, request_id: UUID
    ) -> LeaveRequest | None: ...

    async def list_requests(
        self, tenant_id: UUID, filters: LeaveRequestFilters, page: PageParams
    ) -> tuple[Sequence[LeaveRequest], int]: ...

    async def list_balances(
        self,
        tenant_id: UUID,
        *,
        employee_ids: Sequence[UUID] | None,
        year: int | None = None,
    ) -> Sequence[LeaveBalance]: ...

    async def transition_request(
        self,
        tenant_id: UUID,
        request_id: UUID,
        *,
        from_status: LeaveRequestStatus,
        to_status: LeaveRequestStatus,
        now: datetime,
        decided_by: UUID | None = None,
        decided_at: datetime | None = None,
        decision_note: str | None = None,
        employee_id: UUID | None = None,
    ) -> LeaveRequest | None: ...

    async def deduct_balance(
        self,
        tenant_id: UUID,
        employee_id: UUID,
        leave_type_id: UUID,
        year: int,
        days: int,
    ) -> bool: ...
