from collections.abc import Sequence
from datetime import date
from typing import Any, Protocol
from uuid import UUID

from pydantic import BaseModel

from app.domains.employees.schemas import (
    Employee,
    EmployeeStatus,
    Employment,
    EmploymentType,
)
from app.shared.pagination import PageParams


class EmployeeFilters(BaseModel):
    q: str | None = None
    department_id: UUID | None = None
    position_id: UUID | None = None
    location_id: UUID | None = None
    status: EmployeeStatus | None = None
    manager_id: UUID | None = None


class EmployeeRepository(Protocol):
    async def get(self, tenant_id: UUID, employee_id: UUID) -> Employee | None: ...

    async def email_taken(
        self, tenant_id: UUID, email: str, exclude_id: UUID | None = None
    ) -> bool: ...

    async def code_taken(self, tenant_id: UUID, employee_code: str) -> bool: ...

    async def next_employee_code(self, tenant_id: UUID) -> str: ...

    async def list(
        self, tenant_id: UUID, filters: EmployeeFilters, page: PageParams
    ) -> tuple[Sequence[Employee], int]: ...

    async def add(
        self,
        tenant_id: UUID,
        employee_id: UUID,
        *,
        employee_code: str,
        first_name: str,
        last_name: str,
        email: str,
        phone: str | None,
        department_id: UUID,
        position_id: UUID,
        location_id: UUID,
        manager_id: UUID | None,
        employment_type: EmploymentType,
        status: EmployeeStatus,
        hired_at: date,
    ) -> Employee: ...

    async def update(
        self, tenant_id: UUID, employee_id: UUID, **changes: Any
    ) -> Employee | None: ...

    async def direct_reports(
        self, tenant_id: UUID, manager_id: UUID
    ) -> Sequence[Employee]: ...

    async def clear_manager(
        self, tenant_id: UUID, manager_id: UUID
    ) -> Sequence[UUID]: ...


class EmploymentRepository(Protocol):
    async def current(
        self, tenant_id: UUID, employee_id: UUID
    ) -> Employment | None: ...

    async def history(
        self, tenant_id: UUID, employee_id: UUID
    ) -> Sequence[Employment]: ...

    async def add(
        self,
        tenant_id: UUID,
        employment_id: UUID,
        *,
        employee_id: UUID,
        department_id: UUID,
        position_id: UUID,
        location_id: UUID,
        employment_type: EmploymentType,
        effective_from: date,
        effective_to: date | None = None,
    ) -> Employment: ...

    async def close(
        self, tenant_id: UUID, employment_id: UUID, effective_to: date
    ) -> Employment | None: ...
