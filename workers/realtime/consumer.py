import asyncio
import json
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, date, datetime
from typing import Any, Protocol

from app.shared.logging import get_logger
from app.shared.presence import PresenceFact, PresencePublisher
from app.shared.telemetry import event_type_label, worker_unit
from workers.realtime.mapping import is_realtime_envelope, map_envelope

_log = get_logger("realtime.consumer")

_MAX_BACKOFF_EXPONENT = 32


def _utc_today() -> date:
    return datetime.now(UTC).date()


class KafkaMessage(Protocol):
    value: bytes | None
    offset: int


class EventSource(Protocol):
    async def getmany(
        self, *, timeout_ms: int
    ) -> Mapping[Any, Sequence[KafkaMessage]]: ...

    async def commit(self, offsets: dict[Any, Any] | None = None) -> None: ...


class RealtimeConsumer:
    def __init__(
        self,
        source: EventSource,
        publisher: PresencePublisher,
        *,
        poll_seconds: float,
        backoff_base: float,
        backoff_max: float,
        today: Callable[[], date] = _utc_today,
    ) -> None:
        if poll_seconds <= 0:
            raise ValueError("poll_seconds must be > 0")
        if backoff_base <= 0 or backoff_max < backoff_base:
            raise ValueError("backoff_max must be >= backoff_base > 0")
        self._source = source
        self._publisher = publisher
        self._poll_seconds = poll_seconds
        self._backoff_base = backoff_base
        self._backoff_max = backoff_max
        self._today = today
        self._stopping = asyncio.Event()
        self.started = asyncio.Event()

    def stop(self) -> None:
        self._stopping.set()

    async def run(self) -> None:
        consecutive_failures = 0
        while not self._stopping.is_set():
            try:
                batches = await self._source.getmany(
                    timeout_ms=max(1, round(self._poll_seconds * 1000))
                )
            except Exception as exc:
                consecutive_failures += 1
                _log.warning("consumer_fetch_failed", error=type(exc).__name__)
                await self._pause(self._backoff_seconds(consecutive_failures))
                continue
            consecutive_failures = 0
            self.started.set()
            for partition, messages in batches.items():
                for message in messages:
                    if self._stopping.is_set():
                        return
                    await self._handle(message.value, {partition: message.offset + 1})

    async def _handle(
        self, value: bytes | None, offsets: dict[Any, int] | None = None
    ) -> None:
        envelope = _parse(value)
        event_type = (
            event_type_label(envelope.get("event_type"))
            if envelope is not None
            else "unknown"
        )
        async with worker_unit("realtime", event_type) as unit:
            if envelope is None:
                unit.mark_skipped()
                if not await self._commit(offsets):
                    unit.mark_failed("commit_failed")
                return

            fact = self._project(envelope)
            if fact is None:
                unit.mark_skipped()
            else:
                try:
                    await self._publisher.publish(fact)
                except Exception as exc:
                    unit.mark_failed(type(exc).__name__)
                    _log.warning(
                        "consumer_publish_failed",
                        tenant_id=str(fact.tenant_id),
                        employee_id=str(fact.employee_id),
                        error=type(exc).__name__,
                    )
            if not await self._commit(offsets):
                unit.mark_failed("commit_failed")

    def _project(self, envelope: Mapping[str, Any]) -> PresenceFact | None:
        today = self._today()
        fact = map_envelope(envelope, today=today)
        if fact is None and is_realtime_envelope(envelope, today=today):
            _log.warning(
                "consumer_message_skipped",
                event_id=_event_id(envelope),
                error="invalid_envelope",
            )
        return fact

    async def _commit(self, offsets: dict[Any, int] | None) -> bool:
        try:
            await self._source.commit(offsets)
            return True
        except Exception as exc:
            _log.warning("consumer_commit_failed", error=type(exc).__name__)
            return False

    def _backoff_seconds(self, consecutive_failures: int) -> float:
        exponent = min(consecutive_failures - 1, _MAX_BACKOFF_EXPONENT)
        return min(self._backoff_base * 2**exponent, self._backoff_max)

    async def _pause(self, seconds: float) -> None:
        if seconds <= 0:
            return
        try:
            await asyncio.wait_for(self._stopping.wait(), timeout=seconds)
        except TimeoutError:
            pass


def _parse(value: bytes | None) -> dict[str, Any] | None:
    try:
        envelope = json.loads(value or b"")
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        _log.warning("consumer_message_skipped", error=type(exc).__name__)
        return None
    if not isinstance(envelope, dict):
        _log.warning("consumer_message_skipped", error=type(envelope).__name__)
        return None
    return envelope


def _event_id(envelope: Mapping[str, Any]) -> str | None:
    event_id = envelope.get("event_id")
    return event_id if isinstance(event_id, str) else None
