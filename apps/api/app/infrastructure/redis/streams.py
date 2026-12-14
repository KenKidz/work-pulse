from collections.abc import AsyncGenerator
from contextlib import suppress
from uuid import UUID

from pydantic import ValidationError
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.infrastructure.redis.presence import tenant_channel
from app.shared.logging import get_logger
from app.shared.presence import PresenceFact, PresenceStreamError

_log = get_logger("realtime.stream")


class RedisPresenceStream:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def subscribe(self, tenant_id: UUID) -> AsyncGenerator[PresenceFact, None]:
        channel = tenant_channel(tenant_id)
        pubsub = self._redis.pubsub()
        try:
            await pubsub.subscribe(channel)
            while True:
                message = await pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=1.0
                )
                if message is None:
                    continue
                payload = message.get("data")
                if not isinstance(payload, (bytes, str)):
                    continue
                try:
                    fact = PresenceFact.model_validate_json(payload)
                except ValidationError:
                    _log.warning("presence_fact_skipped", error="invalid_payload")
                    continue
                if fact.tenant_id != tenant_id:
                    continue
                yield fact
        except RedisError as exc:
            _log.warning(
                "presence_stream_failed",
                tenant_id=str(tenant_id),
                error=type(exc).__name__,
            )
            raise PresenceStreamError() from exc
        finally:
            with suppress(RedisError):
                await pubsub.unsubscribe(channel)
            with suppress(RedisError):
                await pubsub.aclose()
