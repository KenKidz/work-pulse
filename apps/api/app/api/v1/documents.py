from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Query

from app.dependencies import DocumentServiceDep, IdentityDep
from app.domains.documents.schemas import (
    Document,
    DocumentCategory,
    DocumentCreate,
    DocumentDownload,
    DocumentListPage,
    DocumentUpdate,
    DocumentUpload,
    DocumentUploadCreate,
)
from app.shared.pagination import PageParamsDep

router = APIRouter(prefix="/employees/{employee_id}/documents")


def _now() -> datetime:
    return datetime.now(UTC)


@router.post(
    "/uploads",
    response_model=DocumentUpload,
    operation_id="createDocumentUpload",
    status_code=201,
)
async def create_document_upload(
    employee_id: UUID,
    payload: DocumentUploadCreate,
    identity: IdentityDep,
    service: DocumentServiceDep,
) -> DocumentUpload:
    return await service.create_upload(identity, employee_id, payload)


@router.post(
    "",
    response_model=Document,
    operation_id="createDocument",
    status_code=201,
)
async def create_document(
    employee_id: UUID,
    payload: DocumentCreate,
    identity: IdentityDep,
    service: DocumentServiceDep,
) -> Document:
    return await service.create(identity, employee_id, payload, _now())


@router.get("", response_model=DocumentListPage, operation_id="listDocuments")
async def list_documents(
    employee_id: UUID,
    identity: IdentityDep,
    service: DocumentServiceDep,
    page: PageParamsDep,
    category: DocumentCategory | None = Query(default=None),
) -> DocumentListPage:
    return await service.list(identity, employee_id, category=category, page=page)


@router.get("/{document_id}", response_model=Document, operation_id="getDocument")
async def get_document(
    employee_id: UUID,
    document_id: UUID,
    identity: IdentityDep,
    service: DocumentServiceDep,
) -> Document:
    return await service.get(identity, employee_id, document_id)


@router.get(
    "/{document_id}/download",
    response_model=DocumentDownload,
    operation_id="downloadDocument",
)
async def download_document(
    employee_id: UUID,
    document_id: UUID,
    identity: IdentityDep,
    service: DocumentServiceDep,
) -> DocumentDownload:
    return await service.download(identity, employee_id, document_id)


@router.patch("/{document_id}", response_model=Document, operation_id="updateDocument")
async def update_document(
    employee_id: UUID,
    document_id: UUID,
    payload: DocumentUpdate,
    identity: IdentityDep,
    service: DocumentServiceDep,
) -> Document:
    return await service.update(identity, employee_id, document_id, payload, _now())


@router.delete("/{document_id}", operation_id="deleteDocument", status_code=204)
async def delete_document(
    employee_id: UUID,
    document_id: UUID,
    identity: IdentityDep,
    service: DocumentServiceDep,
) -> None:
    await service.delete(identity, employee_id, document_id, _now())
