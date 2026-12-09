from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol
from uuid import UUID

MAX_UPLOAD_TTL = timedelta(minutes=10)
MAX_DOWNLOAD_TTL = timedelta(minutes=5)


def staging_key(tenant_id: UUID, upload_id: UUID) -> str:
    return f"staging/{tenant_id}/{upload_id}"


def document_key(tenant_id: UUID, employee_id: UUID, document_id: UUID) -> str:
    return f"documents/{tenant_id}/{employee_id}/{document_id}"


@dataclass(frozen=True, slots=True)
class PresignedUpload:
    url: str
    fields: dict[str, str]
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class PresignedDownload:
    url: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class ObjectStat:
    size_bytes: int
    content_type: str
    metadata: Mapping[str, str]


class ObjectMissingError(Exception):
    pass


class DocumentStorage(Protocol):
    async def create_upload(
        self,
        tenant_id: UUID,
        upload_id: UUID,
        *,
        content_type: str,
        size_bytes: int,
        ttl: timedelta | None = None,
    ) -> PresignedUpload: ...

    async def stat(self, key: str) -> ObjectStat | None: ...

    async def copy(self, source_key: str, destination_key: str) -> None: ...

    async def delete(self, key: str) -> None: ...

    async def presign_download(
        self, key: str, ttl: timedelta | None = None
    ) -> PresignedDownload: ...
