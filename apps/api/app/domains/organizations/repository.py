from collections.abc import Sequence
from typing import Any, Protocol
from uuid import UUID

from pydantic import BaseModel

from app.domains.organizations.schemas import Department, Location, Position
from app.shared.pagination import PageParams


class DepartmentFilters(BaseModel):
    q: str | None = None
    parent_id: UUID | None = None
    include_archived: bool = False


class PositionFilters(BaseModel):
    q: str | None = None
    include_archived: bool = False


class LocationFilters(BaseModel):
    q: str | None = None
    include_archived: bool = False


class DepartmentRepository(Protocol):
    async def get(self, tenant_id: UUID, department_id: UUID) -> Department | None: ...

    async def name_taken(
        self, tenant_id: UUID, name: str, exclude_id: UUID | None = None
    ) -> bool: ...

    async def list(
        self, tenant_id: UUID, filters: DepartmentFilters, page: PageParams
    ) -> tuple[Sequence[Department], int]: ...

    async def add(
        self,
        tenant_id: UUID,
        department_id: UUID,
        name: str,
        parent_department_id: UUID | None,
    ) -> Department: ...

    async def update(
        self, tenant_id: UUID, department_id: UUID, **changes: Any
    ) -> Department | None: ...

    async def ancestor_ids(
        self, tenant_id: UUID, department_id: UUID
    ) -> Sequence[UUID]: ...


class PositionRepository(Protocol):
    async def get(self, tenant_id: UUID, position_id: UUID) -> Position | None: ...

    async def title_taken(
        self, tenant_id: UUID, title: str, exclude_id: UUID | None = None
    ) -> bool: ...

    async def list(
        self, tenant_id: UUID, filters: PositionFilters, page: PageParams
    ) -> tuple[Sequence[Position], int]: ...

    async def add(
        self,
        tenant_id: UUID,
        position_id: UUID,
        title: str,
        description: str | None,
    ) -> Position: ...

    async def update(
        self, tenant_id: UUID, position_id: UUID, **changes: Any
    ) -> Position | None: ...


class LocationRepository(Protocol):
    async def get(self, tenant_id: UUID, location_id: UUID) -> Location | None: ...

    async def name_taken(
        self, tenant_id: UUID, name: str, exclude_id: UUID | None = None
    ) -> bool: ...

    async def list(
        self, tenant_id: UUID, filters: LocationFilters, page: PageParams
    ) -> tuple[Sequence[Location], int]: ...

    async def add(
        self,
        tenant_id: UUID,
        location_id: UUID,
        name: str,
        address: str | None,
        timezone: str,
    ) -> Location: ...

    async def update(
        self, tenant_id: UUID, location_id: UUID, **changes: Any
    ) -> Location | None: ...


class DepartmentUsagePort(Protocol):
    async def count_active_employees(
        self, tenant_id: UUID, department_id: UUID
    ) -> int: ...


class NullDepartmentUsage:
    async def count_active_employees(self, tenant_id: UUID, department_id: UUID) -> int:
        return 0
