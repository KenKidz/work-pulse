import asyncio
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.postgres.models_outbox import EventOutboxRow
from app.shared.logging import get_logger
from app.shared.redaction import redaction_needles, safe_error_text
from app.shared.telemetry import event_type_label, worker_unit

_log = get_logger("relay")

_MAX_BACKOFF_EXPONENT = 32


class OutboxRepository(Protocol):
    async def list_unpublished(self, limit: int) -> Sequence[EventOutboxRow]: ...

    async def mark_published(self, row_id: UUID, at: datetime) -> None: ...

    async def mark_failed(self, row_id: UUID, error: str) -> None: ...


class EnvelopePublisher(Protocol):
    async def publish(self, envelope: dict[str, Any]) -> None: ...


class SessionFactory(Protocol):
    def __call__(self) -> AbstractAsyncContextManager[AsyncSession]: ...


def _string_leaves(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _string_leaves(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _string_leaves(item)


def _safe_error(exc: BaseException, envelope: dict[str, Any]) -> str:
    return safe_error_text(exc, redaction_needles(_string_leaves(envelope)))


def _event_type(envelope: Mapping[str, Any]) -> str:
    return event_type_label(envelope.get("event_type"))


class OutboxRelay:
    def __init__(
        self,
        session_factory: SessionFactory,
        repo: Callable[[AsyncSession], OutboxRepository],
        publisher: EnvelopePublisher,
        *,
        batch_size: int,
        poll_seconds: float,
        backoff_base: float,
        backoff_max: float,
        clock: Callable[[], datetime],
    ) -> None:
        if batch_size < 1:
            raise ValueError("batch_size must be >= 1")
        if poll_seconds <= 0:
            raise ValueError("poll_seconds must be > 0")
        if backoff_base <= 0 or backoff_max < backoff_base:
            raise ValueError("backoff_max must be >= backoff_base > 0")
        self._session_factory = session_factory
        self._repo = repo
        self._publisher = publisher
        self._batch_size = batch_size
        self._poll_seconds = poll_seconds
        self._backoff_base = backoff_base
        self._backoff_max = backoff_max
        self._clock = clock
        self._stopping = asyncio.Event()

    def stop(self) -> None:
        self._stopping.set()

    async def run(self) -> None:
        consecutive_failures = 0
        while not self._stopping.is_set():
            try:
                published, failed = await self._publish_batch()
            except SQLAlchemyError as exc:
                consecutive_failures += 1
                _log.warning("database_unavailable", error=type(exc).__name__)
                await self._pause(self._backoff_seconds(consecutive_failures))
                continue
            if self._stopping.is_set():
                break
            if failed:
                consecutive_failures += 1
                await self._pause(self._backoff_seconds(consecutive_failures))
                continue
            consecutive_failures = 0
            if published < self._batch_size:
                await self._pause(self._poll_seconds)

    async def _publish_batch(self) -> tuple[int, bool]:
        rows = await self._list_unpublished()
        published = 0
        for row in rows:
            if self._stopping.is_set():
                break
            async with worker_unit("relay", _event_type(row.payload)) as unit:
                try:
                    await self._publisher.publish(row.payload)
                except Exception as exc:
                    unit.mark_failed(type(exc).__name__)
                    await self._mark_failed(row.id, _safe_error(exc, row.payload))
                    _log.warning(
                        "publish_failed",
                        event_id=row.event_id,
                        error=type(exc).__name__,
                    )
                    return published, True
            await self._mark_published(row.id)
            published += 1
        return published, False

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

    async def _list_unpublished(self) -> Sequence[EventOutboxRow]:
        async with self._session_factory() as session:
            return await self._repo(session).list_unpublished(self._batch_size)

    async def _mark_published(self, row_id: UUID) -> None:
        async with self._session_factory() as session:
            await self._repo(session).mark_published(row_id, self._clock())
            await session.commit()

    async def _mark_failed(self, row_id: UUID, error: str) -> None:
        async with self._session_factory() as session:
            await self._repo(session).mark_failed(row_id, error)
            await session.commit()
