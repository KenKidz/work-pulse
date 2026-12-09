from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.shared.identity import Role
from app.shared.pagination import Page

MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128
MAX_LOGIN_INPUT_LENGTH = 1024


def normalize_email(email: str) -> str:
    return email.strip().lower()


class User(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    email: str
    role: Role
    employee_id: UUID | None = None
    active: bool
    created_at: datetime
    updated_at: datetime


class UserCredentials(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user: User
    password_hash: str


class Session(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    user_id: UUID
    token_hash: str
    created_at: datetime
    expires_at: datetime


class LoginRequest(BaseModel):
    email: str = Field(max_length=MAX_LOGIN_INPUT_LENGTH)
    password: str = Field(max_length=MAX_LOGIN_INPUT_LENGTH)

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        return normalize_email(value)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(max_length=MAX_LOGIN_INPUT_LENGTH)
    new_password: str = Field(
        min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH
    )


class CreateUser(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(
        min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH
    )
    role: Role
    employee_id: UUID | None = None

    @field_validator("email", mode="before")
    @classmethod
    def _normalize_email(cls, value: object) -> object:
        return normalize_email(value) if isinstance(value, str) else value


class UpdateUser(BaseModel):
    email: str | None = Field(default=None, min_length=3, max_length=320)
    role: Role | None = None
    employee_id: UUID | None = None

    @field_validator("email", mode="before")
    @classmethod
    def _normalize_email(cls, value: object) -> object:
        return normalize_email(value) if isinstance(value, str) else value

    @model_validator(mode="after")
    def _reject_explicit_null_required(self) -> Self:
        for field in ("email", "role"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} must not be null")
        return self


class ResetPasswordRequest(BaseModel):
    new_password: str = Field(
        min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH
    )


class UserListPage(BaseModel):
    items: list[User]
    page: Page
