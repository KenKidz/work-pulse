from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any
from uuid import uuid4

from redis.asyncio import Redis
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.config import Settings, get_settings
from app.domains.identity.credentials import SESSION_COOKIE_NAME
from app.infrastructure.redis.client import get_redis
from app.shared.errors import RateLimitedError, UnauthenticatedError, error_response
from app.shared.logging import get_logger
from app.shared.telemetry import (
    METRICS_PATH,
    ROUTE_TEMPLATE_SCOPE_KEY,
    match_route_template,
    record_rate_limit_fail_open,
    record_rate_limit_throttled,
)

_log = get_logger("rate_limit")

_KEY_PREFIX = "workpulse:rate_limit"

_API_PREFIX = "/api/v1"

_AUTH_LOGIN_PATH = f"{_API_PREFIX}/auth/login"
_AUTH_PASSWORD_PATH = f"{_API_PREFIX}/auth/password"

_EXEMPT_PATHS = frozenset({"/healthz", "/readyz", METRICS_PATH})

_MUTATION_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

_SLIDING_WINDOW_SCRIPT = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
local count = redis.call('ZCARD', key)
if count >= limit then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local retry_after = 1
    if oldest[2] then
        retry_after = math.ceil(tonumber(oldest[2]) + window - now)
        if retry_after < 1 then retry_after = 1 end
    end
    return {0, retry_after}
end

redis.call('ZADD', key, now, member)
redis.call('PEXPIRE', key, math.ceil(window * 1000))
return {1, 0}
"""


class RateLimitTier(StrEnum):
    AUTH = "auth"
    MUTATION = "mutation"


@dataclass(frozen=True, slots=True)
class RateLimitDecision:
    allowed: bool
    retry_after_seconds: int = 0


class RateLimiter:
    def __init__(
        self,
        *,
        redis: Redis | None = None,
        settings: Settings | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._redis = redis
        self._settings = settings if settings is not None else get_settings()
        self._clock = clock

    @classmethod
    def from_settings(
        cls,
        settings: Settings | None = None,
        *,
        redis: Redis | None = None,
        clock: Callable[[], float] = time.time,
    ) -> RateLimiter:
        resolved = settings if settings is not None else get_settings()
        return cls(redis=redis, settings=resolved, clock=clock)

    @property
    def enabled(self) -> bool:
        return self._settings.rate_limit_enabled

    @property
    def settings(self) -> Settings:
        return self._settings

    async def check(self, tier: RateLimitTier, key: str) -> RateLimitDecision:
        if not isinstance(tier, RateLimitTier):
            raise ValueError(f"unknown rate-limit tier: {tier!r}")
        if not key:
            raise ValueError("rate-limit key must be a non-empty string")

        if not self._settings.rate_limit_enabled:
            return RateLimitDecision(allowed=True)

        limit, window = self._tier_budget(tier)
        now = self._clock()
        client = self._redis if self._redis is not None else get_redis()

        try:
            raw = await client.eval(
                _SLIDING_WINDOW_SCRIPT,
                1,
                f"{_KEY_PREFIX}:{tier.value}:{key}",
                f"{float(now):.6f}",
                f"{float(window):.6f}",
                str(limit),
                uuid4().hex,
            )
            decision = _decode_decision(raw)
        except Exception as exc:
            _log.warning(
                "rate_limit_fail_open",
                tier=tier.value,
                error=type(exc).__name__,
            )
            record_rate_limit_fail_open(tier.value)
            return RateLimitDecision(allowed=True)

        if not decision.allowed:
            record_rate_limit_throttled(tier.value)
        return decision

    def _tier_budget(self, tier: RateLimitTier) -> tuple[int, float]:
        if tier is RateLimitTier.AUTH:
            return (
                self._settings.rate_limit_auth_max_requests,
                self._settings.rate_limit_auth_window_seconds,
            )
        return (
            self._settings.rate_limit_mutation_max_requests,
            self._settings.rate_limit_mutation_window_seconds,
        )


def _decode_decision(raw: Any) -> RateLimitDecision:
    if not isinstance(raw, list) or len(raw) < 2:
        raise ValueError("unexpected rate-limit script response")
    if int(raw[0]) == 1:
        return RateLimitDecision(allowed=True)
    return RateLimitDecision(
        allowed=False,
        retry_after_seconds=max(1, int(raw[1])),
    )


def client_ip(request: Request, settings: Settings) -> str:
    client = request.client
    peer = client.host if client is not None else "unknown"
    if peer not in settings.rate_limit_trusted_proxies:
        return peer
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        first = forwarded.split(",", 1)[0].strip()
        if first:
            return first
    return peer


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        limiter: RateLimiter | None = getattr(request.app.state, "rate_limiter", None)
        if limiter is None or not limiter.enabled:
            return await call_next(request)

        tier = self._tier_for(request)
        if tier is None:
            return await call_next(request)

        key = (
            client_ip(request, limiter.settings)
            if tier is RateLimitTier.AUTH
            else await self._mutation_key(request, limiter)
        )
        decision = await limiter.check(tier, key)
        if not decision.allowed:
            matched = match_route_template(request.app, request.scope)
            if matched is not None:
                request.scope[ROUTE_TEMPLATE_SCOPE_KEY] = matched
            return error_response(RateLimitedError(decision.retry_after_seconds))
        return await call_next(request)

    @staticmethod
    def _tier_for(request: Request) -> RateLimitTier | None:
        path = request.url.path.rstrip("/") or "/"
        if path in _EXEMPT_PATHS:
            return None
        if request.method == "POST" and path == _AUTH_LOGIN_PATH:
            return RateLimitTier.AUTH
        if request.method == "PUT" and path == _AUTH_PASSWORD_PATH:
            return RateLimitTier.AUTH
        if request.method in _MUTATION_METHODS and (
            path == _API_PREFIX or path.startswith(f"{_API_PREFIX}/")
        ):
            return RateLimitTier.MUTATION
        return None

    @staticmethod
    async def _mutation_key(request: Request, limiter: RateLimiter) -> str:
        token = request.cookies.get(SESSION_COOKIE_NAME)
        if token:
            from app.dependencies import resolve_session_user_id

            try:
                user_id = await resolve_session_user_id(token, limiter.settings)
            except UnauthenticatedError:
                user_id = None
            except Exception as exc:  # noqa: BLE001 - never fail the request here
                _log.warning(
                    "rate_limit_identity_failed",
                    error=type(exc).__name__,
                )
                user_id = None
            if user_id is not None:
                return str(user_id)
        return client_ip(request, limiter.settings)


__all__ = [
    "RateLimitDecision",
    "RateLimitTier",
    "RateLimitMiddleware",
    "RateLimiter",
    "client_ip",
]
