from datetime import date, datetime
from enum import StrEnum
from typing import Any, Self, cast
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.shared.pagination import Page

MAX_DOCUMENT_SIZE_BYTES = 20 * 1024 * 1024


def _require_no_nul(value: str) -> str:
    if "\x00" in value:
        raise ValueError("must not contain NUL characters")
    return value


ALLOWED_DOCUMENT_CONTENT_TYPES = frozenset(
    {"application/pdf", "image/png", "image/jpeg"}
)


class DocumentCategory(StrEnum):
    CONTRACT = "contract"
    IDENTIFICATION = "identification"
    CERTIFICATION = "certification"
    OTHER = "other"


class DocumentUploadCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content_type: str = Field(
        min_length=1,
        max_length=255,
        json_schema_extra=cast(
            dict[str, Any], {"enum": sorted(ALLOWED_DOCUMENT_CONTENT_TYPES)}
        ),
        description=(
            "Claimed MIME type; must be one of `application/pdf`, `image/png`, "
            "`image/jpeg` (the service returns `document_type_not_allowed` "
            "otherwise)."
        ),
    )
    size_bytes: int = Field(
        ge=1,
        json_schema_extra={"maximum": MAX_DOCUMENT_SIZE_BYTES},
        description=(
            "Claimed size in bytes (`1..20971520`). The 20 MB cap is enforced "
            "by the service so violations return `document_too_large`."
        ),
    )


class DocumentUpload(BaseModel):
    upload_id: UUID = Field(
        description="Opaque id of the staged upload; pass it back to confirm."
    )
    url: str = Field(
        description="Presigned POST target; a credential — never log or cache it."
    )
    fields: dict[str, str] = Field(
        description=(
            "Signed form fields to send verbatim with the file and the "
            "client-supplied `x-amz-meta-filename` field."
        )
    )
    expires_at: datetime


class DocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    upload_id: UUID = Field(
        description=(
            "The staging upload id from `createDocumentUpload`; the object "
            "must still exist at `staging/{tenant_id}/{upload_id}`."
        )
    )
    title: str = Field(min_length=1, max_length=200)
    category: DocumentCategory
    expiry_date: date | None = Field(
        default=None,
        description="Optional `YYYY-MM-DD`; display-only in v1.",
    )

    @field_validator("title", mode="before")
    @classmethod
    def _strip_title(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("title")
    @classmethod
    def _title_has_no_nul(cls, value: str) -> str:
        return _require_no_nul(value)


class Document(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    title: str
    category: DocumentCategory
    expiry_date: date | None = Field(
        default=None,
        description="Optional `YYYY-MM-DD`; the UI flags past dates as expired.",
    )
    filename: str = Field(
        max_length=255,
        description=(
            "Original client-supplied filename (percent-encoded UTF-8 in the "
            "staging object's `x-amz-meta-filename`, at most 255 decoded "
            "characters). Never logged or emitted."
        ),
    )
    content_type: str
    size_bytes: int
    uploaded_by: UUID = Field(
        description="Authenticated user id that confirmed the upload (ADR 0010)."
    )
    created_at: datetime
    updated_at: datetime


class DocumentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    category: DocumentCategory | None = None
    expiry_date: date | None = None

    @field_validator("title", mode="before")
    @classmethod
    def _strip_title(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("title")
    @classmethod
    def _title_has_no_nul(cls, value: str | None) -> str | None:
        return None if value is None else _require_no_nul(value)

    @model_validator(mode="after")
    def _require_one_valid_field(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        for field in ("title", "category"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} must not be null")
        return self


class DocumentDownload(BaseModel):
    url: str = Field(
        description="Presigned GET target; a credential — never log or cache it."
    )
    expires_at: datetime


class DocumentListPage(BaseModel):
    items: list[Document]
    page: Page
