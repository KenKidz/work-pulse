from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Query

from app.dependencies import IdentityDep, UserServiceDep
from app.domains.identity.policies import ensure_can_manage_users
from app.domains.identity.repository import UserFilters
from app.domains.identity.schemas import (
    CreateUser,
    ResetPasswordRequest,
    UpdateUser,
    User,
    UserListPage,
)
from app.shared.identity import Role
from app.shared.pagination import PageParamsDep

router = APIRouter()


def _now() -> datetime:
    return datetime.now(UTC)


@router.get("/users", response_model=UserListPage, operation_id="listUsers")
async def list_users(
    identity: IdentityDep,
    service: UserServiceDep,
    page: PageParamsDep,
    q: str | None = Query(default=None, max_length=200),
    role: Role | None = Query(default=None),
    active: bool | None = Query(default=None),
) -> UserListPage:
    ensure_can_manage_users(identity)
    filters = UserFilters(q=q, role=role, active=active)
    return await service.list(identity, filters, page)


@router.post("/users", response_model=User, operation_id="createUser", status_code=201)
async def create_user(
    payload: CreateUser,
    identity: IdentityDep,
    service: UserServiceDep,
) -> User:
    ensure_can_manage_users(identity)
    return await service.create(identity, payload, _now())


@router.get("/users/{id}", response_model=User, operation_id="getUser")
async def get_user(
    id: UUID,
    identity: IdentityDep,
    service: UserServiceDep,
) -> User:
    ensure_can_manage_users(identity)
    return await service.get(identity, id)


@router.patch("/users/{id}", response_model=User, operation_id="updateUser")
async def update_user(
    id: UUID,
    payload: UpdateUser,
    identity: IdentityDep,
    service: UserServiceDep,
) -> User:
    ensure_can_manage_users(identity)
    return await service.update(identity, id, payload, _now())


@router.post("/users/{id}/activate", response_model=User, operation_id="activateUser")
async def activate_user(
    id: UUID,
    identity: IdentityDep,
    service: UserServiceDep,
) -> User:
    ensure_can_manage_users(identity)
    return await service.activate(identity, id, _now())


@router.post(
    "/users/{id}/deactivate", response_model=User, operation_id="deactivateUser"
)
async def deactivate_user(
    id: UUID,
    identity: IdentityDep,
    service: UserServiceDep,
) -> User:
    ensure_can_manage_users(identity)
    return await service.deactivate(identity, id, _now())


@router.post("/users/{id}/password", status_code=204, operation_id="resetUserPassword")
async def reset_user_password(
    id: UUID,
    payload: ResetPasswordRequest,
    identity: IdentityDep,
    service: UserServiceDep,
) -> None:
    ensure_can_manage_users(identity)
    await service.reset_password(identity, id, payload, _now())
