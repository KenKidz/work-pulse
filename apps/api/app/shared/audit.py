from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from pydantic import BaseModel


class AuditEntryCreate(BaseModel):
    tenant_id: UUID
    actor_id: UUID
    action: str
    entity_type: str
    entity_id: UUID
    occurred_at: datetime
    reason: str | None = None
    changes: dict[str, Any] | None = None


class AuditWriter(Protocol):
    async def write(self, entry: AuditEntryCreate) -> None: ...
