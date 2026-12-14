import asyncio

from redis.asyncio import Redis

from app.config import get_settings

_client: Redis | None = None
_client_loop: asyncio.AbstractEventLoop | None = None


def _running_loop() -> asyncio.AbstractEventLoop | None:
    try:
        return asyncio.get_running_loop()
    except RuntimeError:
        return None


def get_redis() -> Redis:
    global _client, _client_loop
    current_loop = _running_loop()
    if _client is None:
        _client = Redis.from_url(
            get_settings().redis_url,
            socket_connect_timeout=0.5,
            socket_timeout=1,
        )
        _client_loop = current_loop
    elif _client_loop is None and current_loop is not None:
        _client_loop = current_loop
    return _client


async def dispose_redis() -> None:
    global _client, _client_loop
    if _client is None:
        return
    current_loop = _running_loop()
    if (
        _client_loop is not None
        and current_loop is not None
        and _client_loop is not current_loop
    ):
        return
    client = _client
    _client = None
    _client_loop = None
    await client.aclose()
