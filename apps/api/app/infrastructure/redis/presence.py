from uuid import UUID

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.shared.logging import get_logger
from app.shared.presence import PresenceFact

_log = get_logger("realtime.presence")


def tenant_channel(tenant_id: UUID) -> str:
    return f"realtime:tenant:{tenant_id}"


class RedisPresencePublisher:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def publish(self, fact: PresenceFact) -> None:
        try:
            await self._redis.publish(
                tenant_channel(fact.tenant_id), fact.model_dump_json()
            )
        except RedisError as exc:
            _log.warning(
                "presence_publish_failed",
                tenant_id=str(fact.tenant_id),
                employee_id=str(fact.employee_id),
                error=type(exc).__name__,
            )
