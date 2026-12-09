import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from anyio import to_thread
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1 import api_router
from app.config import get_settings
from app.infrastructure.clickhouse.client import dispose_clickhouse
from app.infrastructure.clickhouse.schema import ensure_clickhouse_schema_best_effort
from app.infrastructure.postgres.engine import dispose_engine, get_engine
from app.infrastructure.redis.client import dispose_redis
from app.shared.boot import validate_boot_configuration
from app.shared.errors import DependencyUnavailableError, register_error_handlers
from app.shared.logging import (
    RequestContextMiddleware,
    configure_logging,
    get_logger,
)
from app.shared.rate_limit import RateLimiter, RateLimitMiddleware
from app.shared.telemetry import (
    METRICS_PATH,
    TelemetryMiddleware,
    configure_telemetry,
    get_telemetry,
)

settings = get_settings()
configure_logging(settings.environment)

_log = get_logger("main")


async def _probe_database() -> None:
    async with get_engine().connect() as connection:
        await connection.execute(text("SELECT 1"))


async def check_database_ready(*, timeout_seconds: float | None = None) -> None:
    bound = (
        settings.readyz_timeout_seconds if timeout_seconds is None else timeout_seconds
    )
    try:
        await asyncio.wait_for(_probe_database(), timeout=bound)
    except Exception as exc:
        _log.warning("readiness_probe_failed", error=type(exc).__name__)
        raise DependencyUnavailableError() from None


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await to_thread.run_sync(ensure_clickhouse_schema_best_effort)
    try:
        yield
    finally:
        telemetry = get_telemetry()
        if telemetry is not None:
            await to_thread.run_sync(telemetry.flush)
        await to_thread.run_sync(dispose_clickhouse)
        await dispose_redis()
        await dispose_engine()


def create_app() -> FastAPI:
    validate_boot_configuration()
    configure_telemetry(settings)

    application = FastAPI(
        title=settings.app_name,
        version=settings.version,
        debug=settings.environment == "development",
        lifespan=lifespan,
    )

    application.state.rate_limiter = RateLimiter.from_settings(settings)

    application.add_middleware(RateLimitMiddleware)
    application.add_middleware(RequestContextMiddleware)
    application.add_middleware(TelemetryMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_error_handlers(application)

    @application.get("/healthz", tags=["meta"])
    def healthz() -> dict[str, str]:
        return {"status": "ok", "version": settings.version}

    @application.get("/readyz", tags=["meta"])
    async def readyz() -> dict[str, str]:
        await check_database_ready()
        return {"status": "ready"}

    @application.get(METRICS_PATH, include_in_schema=False)
    def metrics() -> Response:
        telemetry = get_telemetry()
        payload = telemetry.metrics_text() if telemetry is not None else b""
        return Response(
            content=payload,
            media_type="text/plain; version=0.0.4; charset=utf-8",
        )

    application.include_router(api_router, prefix="/api/v1")
    return application


app = create_app()
