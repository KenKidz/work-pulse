from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Any
from urllib.parse import unquote_to_bytes
from uuid import UUID

from uuid_utils.compat import uuid7

from app.domains.documents import events
from app.domains.documents.exceptions import (
    DocumentNotFoundError,
    DocumentTooLargeError,
    DocumentTypeNotAllowedError,
    DocumentUploadNotCompletedError,
    EmployeeNotFoundError,
)
from app.domains.documents.policies import ensure_can_manage, ensure_can_read
from app.domains.documents.repository import (
    DocumentFilters,
    DocumentRepository,
    EmployeeReferenceReader,
    EmployeeScope,
)
from app.domains.documents.schemas import (
    ALLOWED_DOCUMENT_CONTENT_TYPES,
    MAX_DOCUMENT_SIZE_BYTES,
    Document,
    DocumentCategory,
    DocumentCreate,
    DocumentDownload,
    DocumentListPage,
    DocumentUpdate,
    DocumentUpload,
    DocumentUploadCreate,
)
from app.domains.documents.storage import (
    DocumentStorage,
    ObjectMissingError,
    document_key,
    staging_key,
)
from app.shared.audit import AuditEntryCreate, AuditWriter
from app.shared.identity import Identity, Role
from app.shared.outbox import EventOutbox
from app.shared.pagination import PageParams

PII_CHANGED = "changed"
_MAX_FILENAME_LENGTH = 255


def _value(value: object) -> object:
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, DocumentCategory):
        return value.value
    return value


def _claimed_size(metadata: Mapping[str, str]) -> int:
    raw = metadata.get("claimed-size")
    if raw is None:
        raise DocumentUploadNotCompletedError()
    try:
        claimed = int(raw)
    except ValueError:
        raise DocumentUploadNotCompletedError() from None
    if claimed < 1:
        raise DocumentUploadNotCompletedError()
    return claimed


def _filename(metadata: Mapping[str, str]) -> str:
    raw = metadata.get("filename")
    if not raw:
        raise DocumentUploadNotCompletedError()
    try:
        filename = unquote_to_bytes(raw).decode("utf-8")
    except UnicodeDecodeError:
        raise DocumentUploadNotCompletedError() from None
    if not 1 <= len(filename) <= _MAX_FILENAME_LENGTH:
        raise DocumentUploadNotCompletedError()
    if "\x00" in filename:
        raise DocumentUploadNotCompletedError()
    return filename


class DocumentService:
    def __init__(
        self,
        repo: DocumentRepository,
        storage: DocumentStorage,
        employees: EmployeeReferenceReader,
        scope: EmployeeScope,
        audit: AuditWriter,
        outbox: EventOutbox,
    ) -> None:
        self._repo = repo
        self._storage = storage
        self._employees = employees
        self._scope = scope
        self._audit = audit
        self._outbox = outbox

    async def create_upload(
        self, identity: Identity, employee_id: UUID, payload: DocumentUploadCreate
    ) -> DocumentUpload:
        ensure_can_manage(identity)
        await self._ensure_employee(identity.tenant_id, employee_id)
        if payload.content_type not in ALLOWED_DOCUMENT_CONTENT_TYPES:
            raise DocumentTypeNotAllowedError()
        if payload.size_bytes < 1 or payload.size_bytes > MAX_DOCUMENT_SIZE_BYTES:
            raise DocumentTooLargeError()

        upload_id = uuid7()
        presigned = await self._storage.create_upload(
            identity.tenant_id,
            upload_id,
            content_type=payload.content_type,
            size_bytes=payload.size_bytes,
        )
        return DocumentUpload(
            upload_id=upload_id,
            url=presigned.url,
            fields=presigned.fields,
            expires_at=presigned.expires_at,
        )

    async def create(
        self,
        identity: Identity,
        employee_id: UUID,
        payload: DocumentCreate,
        now: datetime,
    ) -> Document:
        ensure_can_manage(identity)
        await self._ensure_employee(identity.tenant_id, employee_id)

        staged = staging_key(identity.tenant_id, payload.upload_id)
        stat = await self._storage.stat(staged)
        if stat is None:
            raise DocumentUploadNotCompletedError()
        if stat.content_type not in ALLOWED_DOCUMENT_CONTENT_TYPES:
            raise DocumentTypeNotAllowedError()
        claimed = _claimed_size(stat.metadata)
        if stat.size_bytes < 1:
            raise DocumentUploadNotCompletedError()
        if stat.size_bytes > MAX_DOCUMENT_SIZE_BYTES or stat.size_bytes > claimed:
            raise DocumentTooLargeError()
        filename = _filename(stat.metadata)

        document_id = uuid7()
        final = document_key(identity.tenant_id, employee_id, document_id)
        try:
            await self._storage.copy(staged, final)
        except ObjectMissingError:
            raise DocumentUploadNotCompletedError() from None
        await self._storage.delete(staged)

        document = await self._repo.create(
            identity.tenant_id,
            document_id,
            employee_id=employee_id,
            title=payload.title,
            category=payload.category,
            expiry_date=payload.expiry_date,
            filename=filename,
            content_type=stat.content_type,
            size_bytes=stat.size_bytes,
            uploaded_by=identity.actor_id,
            now=now,
        )
        await self._outbox.append(
            events.document_uploaded(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                document_id=document.id,
                employee_id=employee_id,
                category=document.category,
            )
        )
        changes: dict[str, Any] = {
            "employee_id": {"old": None, "new": str(employee_id)},
            "category": {"old": None, "new": document.category.value},
            "content_type": {"old": None, "new": document.content_type},
            "size_bytes": {"old": None, "new": document.size_bytes},
            "title": PII_CHANGED,
            "filename": PII_CHANGED,
        }
        if document.expiry_date is not None:
            changes["expiry_date"] = {
                "old": None,
                "new": document.expiry_date.isoformat(),
            }
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="document.uploaded",
                entity_type="document",
                entity_id=document.id,
                occurred_at=now,
                changes=changes,
            )
        )
        return document

    async def update(
        self,
        identity: Identity,
        employee_id: UUID,
        document_id: UUID,
        payload: DocumentUpdate,
        now: datetime,
    ) -> Document:
        ensure_can_manage(identity)
        await self._ensure_employee(identity.tenant_id, employee_id)
        existing = await self._repo.get(identity.tenant_id, employee_id, document_id)
        if existing is None:
            raise DocumentNotFoundError()

        raw_changes = payload.model_dump(exclude_unset=True)
        changes = {
            field: value
            for field, value in raw_changes.items()
            if getattr(existing, field) != value
        }
        if not changes:
            return existing

        updated = await self._repo.update(
            identity.tenant_id, employee_id, document_id, now=now, **changes
        )
        if updated is None:
            raise DocumentNotFoundError()

        audit_changes: dict[str, Any] = {}
        for field in changes:
            if field == "title":
                audit_changes[field] = PII_CHANGED
            else:
                audit_changes[field] = {
                    "old": _value(getattr(existing, field)),
                    "new": _value(getattr(updated, field)),
                }
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="document.updated",
                entity_type="document",
                entity_id=document_id,
                occurred_at=now,
                changes=audit_changes,
            )
        )
        return updated

    async def delete(
        self, identity: Identity, employee_id: UUID, document_id: UUID, now: datetime
    ) -> None:
        ensure_can_manage(identity)
        await self._ensure_employee(identity.tenant_id, employee_id)
        existing = await self._repo.get(identity.tenant_id, employee_id, document_id)
        if existing is None:
            raise DocumentNotFoundError()

        await self._storage.delete(
            document_key(identity.tenant_id, employee_id, document_id)
        )
        result = await self._repo.soft_delete(
            identity.tenant_id, employee_id, document_id, now=now
        )
        if result is None or not result.changed:
            raise DocumentNotFoundError()

        await self._outbox.append(
            events.document_deleted(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                document_id=document_id,
                employee_id=employee_id,
                category=result.document.category,
            )
        )
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="document.deleted",
                entity_type="document",
                entity_id=document_id,
                occurred_at=now,
                changes={"deleted_at": {"old": None, "new": now.isoformat()}},
            )
        )

    async def list(
        self,
        identity: Identity,
        employee_id: UUID,
        *,
        category: DocumentCategory | None = None,
        page: PageParams,
    ) -> DocumentListPage:
        await self._ensure_readable(identity, employee_id)
        items, total = await self._repo.list(
            identity.tenant_id,
            employee_id,
            DocumentFilters(category=category),
            page,
        )
        return DocumentListPage(items=list(items), page=page.make_page(total))

    async def get(
        self, identity: Identity, employee_id: UUID, document_id: UUID
    ) -> Document:
        await self._ensure_readable(identity, employee_id)
        document = await self._repo.get(identity.tenant_id, employee_id, document_id)
        if document is None:
            raise DocumentNotFoundError()
        return document

    async def download(
        self, identity: Identity, employee_id: UUID, document_id: UUID
    ) -> DocumentDownload:
        document = await self.get(identity, employee_id, document_id)
        presigned = await self._storage.presign_download(
            document_key(identity.tenant_id, employee_id, document.id)
        )
        return DocumentDownload(url=presigned.url, expires_at=presigned.expires_at)

    async def _ensure_employee(self, tenant_id: UUID, employee_id: UUID) -> None:
        if not await self._employees.exists(tenant_id, employee_id):
            raise EmployeeNotFoundError()

    async def _ensure_readable(self, identity: Identity, employee_id: UUID) -> None:
        await self._ensure_employee(identity.tenant_id, employee_id)
        visible: Sequence[UUID] = ()
        if identity.role is Role.MANAGER:
            visible = await self._scope.visible_employee_ids(
                identity.tenant_id, identity.employee_id
            )
        ensure_can_read(identity, employee_id, visible)
