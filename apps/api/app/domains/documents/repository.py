from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Protocol
from uuid import UUID

from pydantic import BaseModel

from app.domains.documents.schemas import Document, DocumentCategory
from app.shared.pagination import PageParams


class EmployeeScope(Protocol):
    async def visible_employee_ids(
        self, tenant_id: UUID, manager_employee_id: UUID | None
    ) -> Sequence[UUID]: ...


class EmployeeReferenceReader(Protocol):
    async def exists(self, tenant_id: UUID, employee_id: UUID) -> bool: ...


class DocumentFilters(BaseModel):
    category: DocumentCategory | None = None


@dataclass(frozen=True, slots=True)
class DocumentDeleteResult:
    document: Document
    changed: bool


class DocumentRepository(Protocol):
    async def create(
        self,
        tenant_id: UUID,
        document_id: UUID,
        *,
        employee_id: UUID,
        title: str,
        category: DocumentCategory,
        expiry_date: date | None,
        filename: str,
        content_type: str,
        size_bytes: int,
        uploaded_by: UUID,
        now: datetime,
    ) -> Document: ...

    async def get(
        self, tenant_id: UUID, employee_id: UUID, document_id: UUID
    ) -> Document | None: ...

    async def list(
        self,
        tenant_id: UUID,
        employee_id: UUID,
        filters: DocumentFilters,
        page: PageParams,
    ) -> tuple[Sequence[Document], int]: ...

    async def update(
        self,
        tenant_id: UUID,
        employee_id: UUID,
        document_id: UUID,
        *,
        now: datetime,
        **changes: Any,
    ) -> Document | None: ...

    async def soft_delete(
        self, tenant_id: UUID, employee_id: UUID, document_id: UUID, *, now: datetime
    ) -> DocumentDeleteResult | None: ...
