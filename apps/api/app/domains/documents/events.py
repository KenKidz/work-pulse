from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from uuid_utils.compat import uuid7

from app.domains.documents.schemas import DocumentCategory

EventName = Literal["document.uploaded", "document.deleted"]


def _envelope(
    event_type: EventName,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    data: dict[str, Any],
) -> dict[str, Any]:
    return {
        "event_id": f"evt_{uuid7()}",
        "event_type": event_type,
        "version": 1,
        "tenant_id": str(tenant_id),
        "occurred_at": occurred_at.astimezone(UTC).isoformat(),
        "actor_id": str(actor_id),
        "data": data,
    }


def document_uploaded(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    document_id: UUID,
    employee_id: UUID,
    category: DocumentCategory,
) -> dict[str, Any]:
    return _envelope(
        "document.uploaded",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "document_id": str(document_id),
            "employee_id": str(employee_id),
            "category": category.value,
        },
    )


def document_deleted(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    document_id: UUID,
    employee_id: UUID,
    category: DocumentCategory,
) -> dict[str, Any]:
    return _envelope(
        "document.deleted",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "document_id": str(document_id),
            "employee_id": str(employee_id),
            "category": category.value,
        },
    )
