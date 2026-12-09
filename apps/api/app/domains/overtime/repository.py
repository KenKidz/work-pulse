from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from pydantic import BaseModel

from app.domains.employees.schemas import EmployeeStatus
from app.domains.overtime.schemas import (
    OvertimeRejectedFrom,
    OvertimeRequest,
    OvertimeRequestStatus,
)
from app.shared.pagination import PageParams

OPEN_STATUSES: tuple[OvertimeRequestStatus, ...] = (
    OvertimeRequestStatus.REQUESTED,
    OvertimeRequestStatus.MANAGER_APPROVED,
    OvertimeRequestStatus.HR_VERIFIED,
)


@dataclass(frozen=True, slots=True)
class EmployeeFacts:
    id: UUID
    status: EmployeeStatus
    manager_id: UUID | None


class OvertimeRequestFilters(BaseModel):
    employee_ids: Sequence[UUID] | None = None
    status: OvertimeRequestStatus | None = None
    from_date: date | None = None
    to_date: date | None = None


class OvertimeRepository(Protocol):
    async def employee_facts(
        self, tenant_id: UUID, employee_id: UUID
    ) -> EmployeeFacts | None: ...

    async def lock_employee(self, tenant_id: UUID, employee_id: UUID) -> bool: ...

    async def visible_employee_ids(
        self, tenant_id: UUID, manager_id: UUID | None
    ) -> Sequence[UUID]: ...

    async def find_open_overlap(
        self, tenant_id: UUID, employee_id: UUID, work_date: date
    ) -> Sequence[OvertimeRequest]: ...

    async def create_request(
        self,
        tenant_id: UUID,
        request_id: UUID,
        *,
        employee_id: UUID,
        work_date: date,
        hours: Decimal,
        reason: str | None,
    ) -> OvertimeRequest: ...

    async def get_request(
        self, tenant_id: UUID, request_id: UUID
    ) -> OvertimeRequest | None: ...

    async def list_requests(
        self, tenant_id: UUID, filters: OvertimeRequestFilters, page: PageParams
    ) -> tuple[Sequence[OvertimeRequest], int]: ...

    async def transition_approve(
        self,
        tenant_id: UUID,
        request_id: UUID,
        *,
        approved_by: UUID,
        now: datetime,
        manager_note: str | None = None,
    ) -> OvertimeRequest | None: ...

    async def transition_verify(
        self,
        tenant_id: UUID,
        request_id: UUID,
        *,
        verified_by: UUID,
        now: datetime,
        hr_note: str | None = None,
    ) -> OvertimeRequest | None: ...

    async def transition_reject(
        self,
        tenant_id: UUID,
        request_id: UUID,
        *,
        from_status: OvertimeRejectedFrom,
        rejected_by: UUID,
        now: datetime,
        manager_note: str | None = None,
        hr_note: str | None = None,
    ) -> OvertimeRequest | None: ...

    async def transition_withdraw(
        self,
        tenant_id: UUID,
        request_id: UUID,
        *,
        from_status: OvertimeRequestStatus,
        employee_id: UUID,
        now: datetime,
    ) -> OvertimeRequest | None: ...
