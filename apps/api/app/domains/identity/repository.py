from collections.abc import Sequence
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from pydantic import BaseModel

from app.domains.identity.schemas import Session, User, UserCredentials
from app.shared.identity import Role
from app.shared.pagination import PageParams


class UserFilters(BaseModel):
    q: str | None = None
    role: Role | None = None
    active: bool | None = None


class UserRepository(Protocol):
    async def get(self, tenant_id: UUID, user_id: UUID) -> User | None: ...

    async def get_by_email(self, email: str) -> UserCredentials | None: ...

    async def get_credentials(
        self, tenant_id: UUID, user_id: UUID
    ) -> UserCredentials | None: ...

    async def email_taken(self, email: str, exclude_id: UUID | None = None) -> bool: ...

    async def employee_link_taken(
        self, tenant_id: UUID, employee_id: UUID, exclude_id: UUID | None = None
    ) -> bool: ...

    async def count_active_admins(self, tenant_id: UUID) -> int: ...

    async def list(
        self, tenant_id: UUID, filters: UserFilters, page: PageParams
    ) -> tuple[Sequence[User], int]: ...

    async def add(
        self,
        tenant_id: UUID,
        user_id: UUID,
        *,
        email: str,
        role: Role,
        employee_id: UUID | None,
        password_hash: str,
        active: bool = True,
    ) -> User: ...

    async def update(
        self, tenant_id: UUID, user_id: UUID, **changes: Any
    ) -> User | None: ...


class SessionRepository(Protocol):
    async def add(
        self,
        tenant_id: UUID,
        session_id: UUID,
        *,
        user_id: UUID,
        token_hash: str,
        expires_at: datetime,
    ) -> Session: ...

    async def get_by_token_hash(
        self, token_hash: str, now: datetime
    ) -> Session | None: ...

    async def delete(self, token_hash: str) -> None: ...

    async def delete_for_user(self, tenant_id: UUID, user_id: UUID) -> int: ...


class EmployeeLinkPort(Protocol):
    async def exists(self, tenant_id: UUID, employee_id: UUID) -> bool: ...
