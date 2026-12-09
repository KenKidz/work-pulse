from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from uuid_utils.compat import uuid7

from app.domains.employees.exceptions import EmployeeNotFoundError
from app.domains.identity.credentials import (
    hash_password,
    new_session_token,
    session_token_hash,
    verify_dummy_password,
    verify_password,
)
from app.domains.identity.exceptions import (
    EmployeeLinkTakenError,
    InvalidCredentialsError,
    InvalidPasswordError,
    LastAdminError,
    UnauthenticatedError,
    UserEmailTakenError,
    UserNotFoundError,
)
from app.domains.identity.policies import ADMIN_ROLES
from app.domains.identity.repository import (
    EmployeeLinkPort,
    SessionRepository,
    UserFilters,
    UserRepository,
)
from app.domains.identity.schemas import (
    MAX_PASSWORD_LENGTH,
    ChangePasswordRequest,
    CreateUser,
    LoginRequest,
    ResetPasswordRequest,
    UpdateUser,
    User,
    UserCredentials,
    UserListPage,
    normalize_email,
)
from app.shared.audit import AuditEntryCreate, AuditWriter
from app.shared.identity import Identity
from app.shared.pagination import PageParams


def _ref(value: UUID | None) -> str | None:
    return str(value) if value is not None else None


class AuthService:
    def __init__(
        self,
        users: UserRepository,
        sessions: SessionRepository,
        audit: AuditWriter,
        session_ttl: timedelta,
    ) -> None:
        self._users = users
        self._sessions = sessions
        self._audit = audit
        self._session_ttl = session_ttl

    async def login(self, payload: LoginRequest, now: datetime) -> tuple[User, str]:
        email = normalize_email(payload.email)
        if len(payload.password) > MAX_PASSWORD_LENGTH:
            await verify_dummy_password("oversize")
            raise InvalidCredentialsError()
        credentials = await self._users.get_by_email(email)
        if credentials is None or not credentials.user.active:
            await verify_dummy_password(payload.password)
            raise InvalidCredentialsError()
        if not await verify_password(credentials.password_hash, payload.password):
            raise InvalidCredentialsError()

        token = new_session_token()
        await self._sessions.add(
            credentials.user.tenant_id,
            uuid7(),
            user_id=credentials.user.id,
            token_hash=session_token_hash(token),
            expires_at=now + self._session_ttl,
        )
        return credentials.user, token

    async def logout(self, token: str | None) -> None:
        if token is None:
            return
        await self._sessions.delete(session_token_hash(token))

    async def me(self, token: str | None, now: datetime) -> User:
        credentials = await self._resolve_session(token, now)
        return credentials.user

    async def change_password(
        self,
        token: str | None,
        payload: ChangePasswordRequest,
        now: datetime,
    ) -> None:
        credentials = await self._resolve_session(token, now)
        if len(payload.current_password) > MAX_PASSWORD_LENGTH:
            await verify_dummy_password("oversize")
            raise InvalidPasswordError()
        if not await verify_password(
            credentials.password_hash, payload.current_password
        ):
            raise InvalidPasswordError()

        user = credentials.user
        password_hash = await hash_password(payload.new_password)
        updated = await self._users.update(
            user.tenant_id, user.id, password_hash=password_hash
        )
        if updated is None:  # pragma: no cover — lost race between get and update
            raise UnauthenticatedError()
        await self._sessions.delete_for_user(user.tenant_id, user.id)
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=user.tenant_id,
                actor_id=user.id,
                action="user.password_changed",
                entity_type="user",
                entity_id=user.id,
                occurred_at=now,
                changes={"password": "changed"},
            )
        )

    async def _resolve_session(
        self, token: str | None, now: datetime
    ) -> UserCredentials:
        if token is None:
            raise UnauthenticatedError()
        session = await self._sessions.get_by_token_hash(session_token_hash(token), now)
        if session is None:
            raise UnauthenticatedError()
        credentials = await self._users.get_credentials(
            session.tenant_id, session.user_id
        )
        if credentials is None or not credentials.user.active:
            raise UnauthenticatedError()
        return credentials


class UserService:
    def __init__(
        self,
        users: UserRepository,
        sessions: SessionRepository,
        links: EmployeeLinkPort,
        audit: AuditWriter,
    ) -> None:
        self._users = users
        self._sessions = sessions
        self._links = links
        self._audit = audit

    async def get(self, identity: Identity, user_id: UUID) -> User:
        user = await self._users.get(identity.tenant_id, user_id)
        if user is None:
            raise UserNotFoundError()
        return user

    async def list(
        self,
        identity: Identity,
        filters: UserFilters,
        page: PageParams,
    ) -> UserListPage:
        items, total = await self._users.list(identity.tenant_id, filters, page)
        return UserListPage(items=list(items), page=page.make_page(total))

    async def create(
        self, identity: Identity, payload: CreateUser, now: datetime
    ) -> User:
        tenant_id = identity.tenant_id
        email = normalize_email(payload.email)
        if await self._users.email_taken(email):
            raise UserEmailTakenError()
        if payload.employee_id is not None:
            await self._ensure_link_free(tenant_id, payload.employee_id, None)

        created = await self._users.add(
            tenant_id,
            uuid7(),
            email=email,
            role=payload.role,
            employee_id=payload.employee_id,
            password_hash=await hash_password(payload.password),
        )
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=tenant_id,
                actor_id=identity.actor_id,
                action="user.created",
                entity_type="user",
                entity_id=created.id,
                occurred_at=now,
                changes={
                    "email": "changed",
                    "role": {"old": None, "new": created.role.value},
                    "employee_id": {
                        "old": None,
                        "new": _ref(created.employee_id),
                    },
                },
            )
        )
        return created

    async def update(
        self,
        identity: Identity,
        user_id: UUID,
        payload: UpdateUser,
        now: datetime,
    ) -> User:
        tenant_id = identity.tenant_id
        existing = await self.get(identity, user_id)
        changes: dict[str, Any] = payload.model_dump(exclude_unset=True)
        if not changes:
            return existing

        if "email" in changes and changes["email"] is not None:
            changes["email"] = normalize_email(changes["email"])
            if changes["email"] != existing.email and await self._users.email_taken(
                changes["email"], exclude_id=user_id
            ):
                raise UserEmailTakenError()
        if (
            existing.active
            and "role" in changes
            and existing.role in ADMIN_ROLES
            and changes["role"] not in ADMIN_ROLES
            and await self._users.count_active_admins(tenant_id) <= 1
        ):
            raise LastAdminError()
        if "employee_id" in changes and changes["employee_id"] is not None:
            await self._ensure_link_free(
                tenant_id, changes["employee_id"], exclude_id=user_id
            )

        updated = await self._users.update(tenant_id, user_id, **changes)
        if updated is None:  # pragma: no cover — lost race between get and update
            raise UserNotFoundError()

        await self._audit.write(
            AuditEntryCreate(
                tenant_id=tenant_id,
                actor_id=identity.actor_id,
                action="user.updated",
                entity_type="user",
                entity_id=user_id,
                occurred_at=now,
                changes={field: "changed" for field in changes},
            )
        )
        return updated

    async def activate(self, identity: Identity, user_id: UUID, now: datetime) -> User:
        existing = await self.get(identity, user_id)
        if existing.active:
            return existing

        updated = await self._users.update(identity.tenant_id, user_id, active=True)
        if updated is None:  # pragma: no cover — lost race between get and update
            raise UserNotFoundError()
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="user.activated",
                entity_type="user",
                entity_id=user_id,
                occurred_at=now,
                changes={"active": {"old": False, "new": True}},
            )
        )
        return updated

    async def deactivate(
        self, identity: Identity, user_id: UUID, now: datetime
    ) -> User:
        existing = await self.get(identity, user_id)
        if not existing.active:
            return existing

        if (
            existing.role in ADMIN_ROLES
            and await self._users.count_active_admins(identity.tenant_id) <= 1
        ):
            raise LastAdminError()

        updated = await self._users.update(identity.tenant_id, user_id, active=False)
        if updated is None:  # pragma: no cover — lost race between get and update
            raise UserNotFoundError()
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="user.deactivated",
                entity_type="user",
                entity_id=user_id,
                occurred_at=now,
                changes={"active": {"old": True, "new": False}},
            )
        )
        return updated

    async def reset_password(
        self,
        identity: Identity,
        user_id: UUID,
        payload: ResetPasswordRequest,
        now: datetime,
    ) -> None:
        tenant_id = identity.tenant_id
        await self.get(identity, user_id)

        updated = await self._users.update(
            tenant_id, user_id, password_hash=await hash_password(payload.new_password)
        )
        if updated is None:  # pragma: no cover — lost race between get and update
            raise UserNotFoundError()
        await self._sessions.delete_for_user(tenant_id, user_id)
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=tenant_id,
                actor_id=identity.actor_id,
                action="user.password_reset",
                entity_type="user",
                entity_id=user_id,
                occurred_at=now,
                changes={"password": "changed"},
            )
        )

    async def _ensure_link_free(
        self, tenant_id: UUID, employee_id: UUID, exclude_id: UUID | None
    ) -> None:
        if not await self._links.exists(tenant_id, employee_id):
            raise EmployeeNotFoundError()
        if await self._users.employee_link_taken(
            tenant_id, employee_id, exclude_id=exclude_id
        ):
            raise EmployeeLinkTakenError()
