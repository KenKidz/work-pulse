from collections.abc import Mapping, Sequence
from typing import Protocol
from uuid import UUID


class ReferenceLabels(Protocol):
    async def labels(
        self, tenant_id: UUID, dimension: str, keys: Sequence[str]
    ) -> Mapping[str, str]: ...


class EmployeeScope(Protocol):
    async def visible_employee_ids(
        self, tenant_id: UUID, manager_employee_id: UUID | None
    ) -> Sequence[UUID]: ...
