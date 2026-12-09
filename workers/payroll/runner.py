import asyncio
from collections.abc import Awaitable, Callable, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from app.domains.payroll.schemas import PayrollRun
from app.shared.logging import get_logger
from app.shared.telemetry import worker_unit

_log = get_logger("payroll.worker")

PAYROLL_RUN_UNIT = "payroll.run"

_MAX_BACKOFF_EXPONENT = 32


def _utc_now() -> datetime:
    return datetime.now(UTC)


class QueuedRunRepository(Protocol):
    async def queued_run_ids(self, limit: int) -> Sequence[UUID]: ...


class RunCalculator(Protocol):
    async def calculate_run(
        self, run_id: UUID, now: datetime, *, tenant_id: UUID | None = None
    ) -> PayrollRun: ...


class JobUnit(Protocol):
    async def queued_run_ids(self, limit: int) -> Sequence[UUID]: ...

    async def calculate(self, run_id: UUID, now: datetime) -> PayrollRun: ...


@dataclass(frozen=True, slots=True)
class PayrollJobUnit:
    repo: QueuedRunRepository
    service: RunCalculator
    commit: Callable[[], Awaitable[None]]

    async def queued_run_ids(self, limit: int) -> Sequence[UUID]:
        return await self.repo.queued_run_ids(limit)

    async def calculate(self, run_id: UUID, now: datetime) -> PayrollRun:
        run = await self.service.calculate_run(run_id, now)
        await self.commit()
        return run


class UnitFactory(Protocol):
    def __call__(self) -> AbstractAsyncContextManager[JobUnit]: ...


class PayrollRunWorker:
    def __init__(
        self,
        unit_factory: UnitFactory,
        *,
        batch_size: int,
        poll_seconds: float,
        backoff_base: float,
        backoff_max: float,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        if batch_size < 1:
            raise ValueError("batch_size must be >= 1")
        if poll_seconds <= 0:
            raise ValueError("poll_seconds must be > 0")
        if backoff_base <= 0 or backoff_max < backoff_base:
            raise ValueError("backoff_max must be >= backoff_base > 0")
        self._unit_factory = unit_factory
        self._batch_size = batch_size
        self._poll_seconds = poll_seconds
        self._backoff_base = backoff_base
        self._backoff_max = backoff_max
        self._clock = clock
        self._stopping = asyncio.Event()
        self.started = asyncio.Event()

    def stop(self) -> None:
        self._stopping.set()

    async def run(self) -> None:
        consecutive_failures = 0
        while not self._stopping.is_set():
            try:
                processed, failures = await self._drain()
            except Exception as exc:
                consecutive_failures += 1
                _log.warning("payroll_worker_pass_failed", error=type(exc).__name__)
                await self._pause(self._backoff_seconds(consecutive_failures))
                continue
            if self._stopping.is_set():
                break
            if failures:
                consecutive_failures += failures
                await self._pause(self._backoff_seconds(consecutive_failures))
                continue
            consecutive_failures = 0
            if processed < self._batch_size:
                await self._pause(self._poll_seconds)

    async def run_once(self) -> int:
        processed, _ = await self._drain()
        return processed

    async def _drain(self) -> tuple[int, int]:
        async with self._unit_factory() as unit:
            run_ids = list(await unit.queued_run_ids(self._batch_size))
        self.started.set()

        processed = 0
        failures = 0
        for run_id in run_ids:
            if self._stopping.is_set():
                break
            async with worker_unit("payroll", PAYROLL_RUN_UNIT) as unit_span:
                try:
                    async with self._unit_factory() as unit:
                        run = await unit.calculate(run_id, self._clock())
                except Exception as exc:
                    unit_span.mark_failed(type(exc).__name__)
                    failures += 1
                    _log.warning(
                        "payroll_run_failed",
                        run_id=str(run_id),
                        error=type(exc).__name__,
                    )
                    continue
                processed += 1
                _log.info(
                    "payroll_run_processed",
                    run_id=str(run_id),
                    status=run.status.value,
                )
        return processed, failures

    def _backoff_seconds(self, consecutive_failures: int) -> float:
        exponent = min(max(consecutive_failures - 1, 0), _MAX_BACKOFF_EXPONENT)
        return min(self._backoff_base * 2**exponent, self._backoff_max)

    async def _pause(self, seconds: float) -> None:
        if seconds <= 0:
            return
        try:
            await asyncio.wait_for(self._stopping.wait(), timeout=seconds)
        except TimeoutError:
            pass
