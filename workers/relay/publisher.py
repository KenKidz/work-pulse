import json
from typing import Any

from aiokafka import AIOKafkaProducer
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from aiokafka.errors import KafkaError, TopicAlreadyExistsError

from app.shared.circuit_breaker import CircuitBreaker
from app.shared.logging import get_logger
from app.shared.outbox import kafka_message_key

_log = get_logger("relay.publisher")

REPORT_RETENTION_MS = 26 * 31 * 24 * 60 * 60 * 1000


class KafkaEnvelopePublisher:
    def __init__(
        self,
        *,
        bootstrap_servers: str,
        topic: str,
        partitions: int = 1,
        retention_ms: int = REPORT_RETENTION_MS,
        request_timeout_ms: int = 40_000,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        self._bootstrap_servers = bootstrap_servers
        self._topic = topic
        self._partitions = partitions
        self._retention_ms = retention_ms
        self._request_timeout_ms = request_timeout_ms
        self._producer: AIOKafkaProducer | None = None
        self._breaker = breaker or CircuitBreaker.from_settings("kafka")

    async def start(self) -> None:
        try:
            await self._connect()
        except KafkaError as exc:
            _log.warning(
                "broker_unavailable_at_startup",
                bootstrap_servers=self._bootstrap_servers,
                error=type(exc).__name__,
            )

    async def publish(self, envelope: dict[str, Any]) -> None:
        await self._breaker.call(lambda: self._publish(envelope))

    async def _publish(self, envelope: dict[str, Any]) -> None:
        producer = await self._connect()
        await producer.send_and_wait(
            self._topic,
            key=kafka_message_key(envelope).encode("utf-8"),
            value=json.dumps(envelope).encode("utf-8"),
        )

    async def stop(self) -> None:
        producer, self._producer = self._producer, None
        if producer is not None:
            await producer.stop()

    async def _connect(self) -> AIOKafkaProducer:
        if self._producer is None:
            await self._ensure_topic()
            producer = AIOKafkaProducer(
                bootstrap_servers=self._bootstrap_servers,
                request_timeout_ms=self._request_timeout_ms,
            )
            await producer.start()
            self._producer = producer
        return self._producer

    async def _ensure_topic(self) -> None:
        admin = AIOKafkaAdminClient(
            bootstrap_servers=self._bootstrap_servers,
            request_timeout_ms=self._request_timeout_ms,
        )
        await admin.start()
        try:
            try:
                await admin.create_topics(
                    [
                        NewTopic(
                            name=self._topic,
                            num_partitions=self._partitions,
                            replication_factor=1,
                            topic_configs={"retention.ms": str(self._retention_ms)},
                        )
                    ]
                )
            except TopicAlreadyExistsError:
                pass
        finally:
            await admin.close()
