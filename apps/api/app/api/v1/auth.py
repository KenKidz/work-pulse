from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Response

from app.config import Settings
from app.dependencies import (
    AuthServiceDep,
    CurrentUserDep,
    SessionTokenDep,
    SettingsDep,
)
from app.domains.identity.credentials import SESSION_COOKIE_NAME
from app.domains.identity.schemas import ChangePasswordRequest, LoginRequest, User

router = APIRouter()


def _now() -> datetime:
    return datetime.now(UTC)


def _session_cookie_kwargs(settings: Settings) -> dict[str, Any]:
    return {
        "path": "/",
        "httponly": True,
        "samesite": "lax",
        "secure": settings.session_cookie_secure,
    }


@router.post("/auth/login", response_model=User, operation_id="login")
async def login(
    payload: LoginRequest,
    response: Response,
    service: AuthServiceDep,
    settings: SettingsDep,
) -> User:
    user, token = await service.login(payload, _now())
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        **_session_cookie_kwargs(settings),
    )
    return user


@router.post("/auth/logout", status_code=204, operation_id="logout")
async def logout(
    response: Response,
    service: AuthServiceDep,
    settings: SettingsDep,
    token: SessionTokenDep = None,
) -> None:
    await service.logout(token)
    response.delete_cookie(key=SESSION_COOKIE_NAME, **_session_cookie_kwargs(settings))


@router.get("/auth/me", response_model=User, operation_id="getCurrentUser")
async def get_me(user: CurrentUserDep) -> User:
    return user


@router.put("/auth/password", status_code=204, operation_id="changePassword")
async def change_password(
    payload: ChangePasswordRequest,
    service: AuthServiceDep,
    token: SessionTokenDep = None,
) -> None:
    await service.change_password(token, payload, _now())
