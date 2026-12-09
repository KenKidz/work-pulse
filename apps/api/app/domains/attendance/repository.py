from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Any, Protocol
from uuid import UUID

from pydantic import BaseModel

from app.domains.attendance.schemas import AttendanceRecord, Shift, WorkMode
from app.domains.employees.schemas import EmployeeStatus
from app.shared.pagination import PageParams


class AttendanceFilters(BaseModel):
    employee_ids: Sequence[UUID] | None = None
    from_date: date | None = None
    to_date: date | None = None
    late: bool | None = None


@dataclass(frozen=True, slots=True)
class EmployeeContext:
    id: UUID
    status: EmployeeStatus
    location_id: UUID
    timezone: str
    manager_id: UUID | None


class AttendanceRepository(Protocol):
    async def get(
        self, tenant_id: UUID, record_id: UUID
    ) -> AttendanceRecord | None: ...

    async def open_for_employee(
        self, tenant_id: UUID, employee_id: UUID
    ) -> AttendanceRecord | None: ...

    async def list(
        self, tenant_id: UUID, filters: AttendanceFilters, page: PageParams
    ) -> tuple[Sequence[AttendanceRecord], int]: ...

    async def for_workday(
        self,
        tenant_id: UUID,
        workday: date,
        employee_ids: Sequence[UUID] | None = None,
    ) -> Sequence[AttendanceRecord]: ...

    async def add(
        self,
        tenant_id: UUID,
        record_id: UUID,
        *,
        employee_id: UUID,
        workday: date,
        checked_in_at: datetime,
        work_mode: WorkMode,
        late: bool,
        shift_id: UUID | None,
        check_in_note: str | None,
        minutes_late: int | None = None,
    ) -> AttendanceRecord: ...

    async def close(
        self,
        tenant_id: UUID,
        record_id: UUID,
        *,
        checked_out_at: datetime,
        duration_minutes: int,
        check_out_note: str | None,
    ) -> AttendanceRecord | None: ...

    async def employee_context(
        self, tenant_id: UUID, employee_id: UUID
    ) -> EmployeeContext | None: ...

    async def visible_employees(
        self, tenant_id: UUID, *, manager_id: UUID | None = None
    ) -> Sequence[EmployeeContext]: ...

    async def covers_leave(
        self, tenant_id: UUID, employee_id: UUID, workday: date
    ) -> bool: ...

    async def leave_coverage(self, tenant_id: UUID, workday: date) -> set[UUID]: ...


class ShiftRepository(Protocol):
    async def list(self, tenant_id: UUID) -> Sequence[Shift]: ...

    async def get(self, tenant_id: UUID, shift_id: UUID) -> Shift | None: ...

    async def scope_taken(
        self,
        tenant_id: UUID,
        location_id: UUID | None,
        exclude_id: UUID | None = None,
    ) -> bool: ...

    async def add(
        self,
        tenant_id: UUID,
        shift_id: UUID,
        *,
        name: str,
        start_time: time,
        end_time: time,
        grace_minutes: int,
        location_id: UUID | None,
    ) -> Shift: ...

    async def update(
        self, tenant_id: UUID, shift_id: UUID, **changes: Any
    ) -> Shift | None: ...
