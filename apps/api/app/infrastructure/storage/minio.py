from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any, Protocol, TypeVar, cast
from uuid import UUID

import anyio
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.config import Settings, get_settings
from app.domains.documents.storage import (
    MAX_DOWNLOAD_TTL,
    MAX_UPLOAD_TTL,
    DocumentStorage,
    ObjectMissingError,
    ObjectStat,
    PresignedDownload,
    PresignedUpload,
    staging_key,
)
from app.shared.circuit_breaker import CircuitBreaker

T = TypeVar("T")

_REGION = "us-east-1"

_NOT_FOUND_CODES = frozenset({"404", "NoSuchKey", "NotFound"})


class S3Client(Protocol):
    def generate_presigned_post(
        self,
        *,
        Bucket: str,
        Key: str,
        Fields: dict[str, str],
        Conditions: list[Any],
        ExpiresIn: int,
    ) -> dict[str, Any]: ...

    def generate_presigned_url(
        self,
        ClientMethod: str,
        Params: dict[str, Any],
        ExpiresIn: int,
    ) -> str: ...

    def head_object(self, *, Bucket: str, Key: str) -> dict[str, Any]: ...

    def copy_object(
        self, *, Bucket: str, Key: str, CopySource: dict[str, str]
    ) -> dict[str, Any]: ...

    def delete_object(self, *, Bucket: str, Key: str) -> dict[str, Any]: ...


class MinioDocumentStorage(DocumentStorage):
    def __init__(
        self,
        *,
        client: S3Client,
        bucket: str,
        upload_ttl_seconds: int,
        download_ttl_seconds: int,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        self._client = client
        self._bucket = bucket
        self._upload_ttl_seconds = upload_ttl_seconds
        self._download_ttl_seconds = download_ttl_seconds
        self._breaker = breaker or CircuitBreaker.from_settings("minio")

    async def _call(self, operation: Callable[[], T]) -> T:
        return await self._breaker.call(lambda: anyio.to_thread.run_sync(operation))

    async def _presign(self, operation: Callable[[], T]) -> T:
        self._breaker.guard()
        return await anyio.to_thread.run_sync(operation)

    async def create_upload(
        self,
        tenant_id: UUID,
        upload_id: UUID,
        *,
        content_type: str,
        size_bytes: int,
        ttl: timedelta | None = None,
    ) -> PresignedUpload:
        seconds = _ttl_seconds(ttl, self._upload_ttl_seconds, MAX_UPLOAD_TTL)
        key = staging_key(tenant_id, upload_id)
        claimed = str(size_bytes)
        fields = {
            "Content-Type": content_type,
            "x-amz-meta-claimed-size": claimed,
        }
        conditions: list[Any] = [
            {"key": key},
            {"Content-Type": content_type},
            {"x-amz-meta-claimed-size": claimed},
            ["starts-with", "$x-amz-meta-filename", ""],
            ["content-length-range", 1, size_bytes],
        ]
        expires_at = datetime.now(UTC) + timedelta(seconds=seconds)
        response = await self._presign(
            partial(
                self._client.generate_presigned_post,
                Bucket=self._bucket,
                Key=key,
                Fields=fields,
                Conditions=conditions,
                ExpiresIn=seconds,
            )
        )
        return PresignedUpload(
            url=str(response["url"]),
            fields=dict(response["fields"]),
            expires_at=expires_at,
        )

    async def stat(self, key: str) -> ObjectStat | None:
        missing = False

        def head() -> dict[str, Any]:
            nonlocal missing
            try:
                return self._client.head_object(Bucket=self._bucket, Key=key)
            except ClientError as exc:
                if _is_missing(exc):
                    missing = True
                    return {}
                raise

        head_result = await self._call(head)
        if missing:
            return None
        metadata = {
            str(name).lower(): str(value)
            for name, value in (head_result.get("Metadata") or {}).items()
        }
        return ObjectStat(
            size_bytes=int(head_result.get("ContentLength", 0)),
            content_type=str(head_result.get("ContentType", "")),
            metadata=metadata,
        )

    async def copy(self, source_key: str, destination_key: str) -> None:
        missing = False

        def copy_object() -> None:
            nonlocal missing
            try:
                self._client.copy_object(
                    Bucket=self._bucket,
                    Key=destination_key,
                    CopySource={"Bucket": self._bucket, "Key": source_key},
                )
            except ClientError as exc:
                if _is_missing(exc):
                    missing = True
                    return
                raise

        await self._call(copy_object)
        if missing:
            raise ObjectMissingError()

    async def delete(self, key: str) -> None:
        await self._call(
            partial(self._client.delete_object, Bucket=self._bucket, Key=key)
        )

    async def presign_download(
        self, key: str, ttl: timedelta | None = None
    ) -> PresignedDownload:
        seconds = _ttl_seconds(ttl, self._download_ttl_seconds, MAX_DOWNLOAD_TTL)
        expires_at = datetime.now(UTC) + timedelta(seconds=seconds)
        url = await self._presign(
            partial(
                self._client.generate_presigned_url,
                "get_object",
                Params={"Bucket": self._bucket, "Key": key},
                ExpiresIn=seconds,
            )
        )
        return PresignedDownload(url=str(url), expires_at=expires_at)


def create_document_storage(settings: Settings | None = None) -> MinioDocumentStorage:
    resolved = settings or get_settings()
    client = cast(
        S3Client,
        boto3.client(
            "s3",
            endpoint_url=resolved.storage_endpoint,
            aws_access_key_id=resolved.storage_access_key,
            aws_secret_access_key=resolved.storage_secret_key,
            region_name=_REGION,
            use_ssl=resolved.storage_endpoint.lower().startswith("https://"),
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                connect_timeout=resolved.storage_connect_timeout_seconds,
                read_timeout=resolved.storage_read_timeout_seconds,
                retries={"total_max_attempts": 1},
            ),
        ),
    )
    return MinioDocumentStorage(
        client=client,
        bucket=resolved.storage_bucket,
        upload_ttl_seconds=resolved.storage_upload_ttl_seconds,
        download_ttl_seconds=resolved.storage_download_ttl_seconds,
        breaker=CircuitBreaker.from_settings("minio", resolved),
    )


_storage: MinioDocumentStorage | None = None


def get_document_storage() -> MinioDocumentStorage:
    global _storage
    if _storage is None:
        _storage = create_document_storage()
    return _storage


def _ttl_seconds(
    ttl: timedelta | None, default_seconds: int, maximum: timedelta
) -> int:
    requested = default_seconds if ttl is None else int(ttl.total_seconds())
    return max(1, min(requested, int(maximum.total_seconds())))


def _is_missing(exc: ClientError) -> bool:
    error = exc.response.get("Error") or {}
    return str(error.get("Code", "")) in _NOT_FOUND_CODES


__all__ = [
    "MinioDocumentStorage",
    "S3Client",
    "create_document_storage",
    "get_document_storage",
]
