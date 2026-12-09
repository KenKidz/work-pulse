from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Protocol

from app.domains.reports.schemas import (
    AssignmentRow,
    AttendanceFact,
    EmployeeRow,
    LeaveFact,
    OvertimeFact,
)
from app.shared.logging import get_logger
from app.shared.telemetry import (
    event_type_label,
    record_cdc_dropped_delete,
    record_cdc_reference_miss,
    record_cdc_sink_error,
    worker_unit,
)
from workers.cdc_sink.mapping import (
    CdcMappingError,
    Change,
    Heartbeat,
    LeaveTypeBook,
    UnknownLeaveTypeError,
    decode_assignment,
    decode_attendance,
    decode_employee,
    decode_leave,
    decode_leave_type,
    decode_overtime,
    parse_message,
)

_log = get_logger("cdc_sink.consumer")

_MAX_BACKOFF_EXPONENT = 32

_REFERENCE_RETRIES = 3

Event = Change | Heartbeat


class KafkaMessage(Protocol):
    value: bytes | None


class EventSource(Protocol):
    async def getmany(
        self, *, timeout_ms: int
    ) -> Mapping[Any, Sequence[KafkaMessage]]: ...

    async def commit(self) -> None: ...


class CdcProjectionWriter(Protocol):
    def readiness(self) -> tuple[int, datetime] | None: ...

    def mark_rebuilding(self) -> None: ...

    def mark_ready(self) -> None: ...

    def flush(self) -> None: ...

    def upsert_employee(self, row: EmployeeRow, updated_at: datetime) -> None: ...

    def upsert_assignment(self, row: AssignmentRow, updated_at: datetime) -> None: ...

    def upsert_attendance(self, fact: AttendanceFact, updated_at: datetime) -> None: ...

    def upsert_overtime(self, fact: OvertimeFact, updated_at: datetime) -> None: ...

    def upsert_leave(self, fact: LeaveFact, updated_at: datetime) -> None: ...


class CdcSinkConsumer:
    def __init__(
        self,
        source: EventSource,
        writer: CdcProjectionWriter,
        *,
        poll_seconds: float,
        backoff_base: float,
        backoff_max: float,
        fresh_group: bool = False,
        leave_types: LeaveTypeBook | None = None,
        reference_retries: int = _REFERENCE_RETRIES,
    ) -> None:
        if poll_seconds <= 0:
            raise ValueError("poll_seconds must be > 0")
        if backoff_base <= 0 or backoff_max < backoff_base:
            raise ValueError("backoff_max must be >= backoff_base > 0")
        if reference_retries < 0:
            raise ValueError("reference_retries must be >= 0")
        self._source = source
        self._writer = writer
        self._poll_seconds = poll_seconds
        self._backoff_base = backoff_base
        self._backoff_max = backoff_max
        self._fresh_group = fresh_group
        self._leave_types = leave_types if leave_types is not None else LeaveTypeBook()
        self._reference_retries = reference_retries
        self._stopping = asyncio.Event()
        self._evidence_seen = False
        self.started = asyncio.Event()

    def stop(self) -> None:
        self._stopping.set()

    async def run(self) -> None:
        if self._fresh_group and not await self._fence():
            return

        consecutive_failures = 0
        while not self._stopping.is_set():
            try:
                batches = await self._source.getmany(
                    timeout_ms=max(1, round(self._poll_seconds * 1000))
                )
            except Exception as exc:
                consecutive_failures += 1
                _log.warning("cdc_sink_fetch_failed", error=type(exc).__name__)
                await self._pause(self._backoff_seconds(consecutive_failures))
                continue
            consecutive_failures = 0
            self.started.set()

            values = [
                message.value for messages in batches.values() for message in messages
            ]
            if not values:
                continue

            self._warm_batch_references(values)

            evidence_ts: datetime | None = None
            for value in values:
                if self._stopping.is_set():
                    return
                seen = await self._handle(value)
                if seen is not None and (evidence_ts is None or seen > evidence_ts):
                    evidence_ts = seen
            if self._stopping.is_set():
                return

            if not await self._flush_with_retry():
                return
            if evidence_ts is not None and not await self._ready_with_retry(
                evidence_ts
            ):
                return
            if not await self._commit():
                _log.warning("cdc_sink_commit_failed")

    async def _fence(self) -> bool:
        failures = 0
        while not self._stopping.is_set():
            try:
                self._writer.mark_rebuilding()
                return True
            except Exception as exc:
                failures += 1
                record_cdc_sink_error()
                _log.warning(
                    "cdc_sink_readiness_failed",
                    error=type(exc).__name__,
                    operation="fence",
                )
                await self._pause(self._backoff_seconds(failures))
        return False

    async def _handle(self, value: bytes | None) -> datetime | None:
        if not value:
            return None
        try:
            event = parse_message(value)
        except CdcMappingError as exc:
            _log.warning(
                "cdc_sink_message_skipped",
                error="invalid_envelope",
                reason=str(exc),
            )
            return None

        if event is None:
            _log.warning("cdc_sink_message_skipped", error="malformed_envelope")
            return None

        label = (
            "cdc.heartbeat" if isinstance(event, Heartbeat) else f"cdc.{event.table}"
        )
        async with worker_unit("cdc_sink", event_type_label(label)) as unit:
            outcome = await self._process(event)
            if outcome in ("skipped", "stopped"):
                unit.mark_skipped()

        if outcome != "succeeded":
            return None
        if isinstance(event, Heartbeat):
            return event.commit_ts
        return event.commit_ts if event.snapshot_done else None

    async def _process(self, event: Event) -> str:
        if isinstance(event, Heartbeat):
            return "succeeded"
        if event.dropped:
            record_cdc_dropped_delete()
            return "succeeded"
        return await self._apply(event)

    async def _apply(self, change: Change) -> str:
        reference_failures = 0
        failures = 0
        while not self._stopping.is_set():
            try:
                self._apply_change(change, allow_unknown_type=False)
                return "succeeded"
            except UnknownLeaveTypeError:
                reference_failures += 1
                if reference_failures <= self._reference_retries:
                    _log.warning("cdc_sink_reference_wait", table=change.table)
                    await self._pause(self._backoff_seconds(reference_failures))
                    continue
                try:
                    self._apply_change(change, allow_unknown_type=True)
                except CdcMappingError as exc:
                    _log.warning(
                        "cdc_sink_message_skipped",
                        table=change.table,
                        error="invalid_row",
                        reason=str(exc),
                    )
                    return "skipped"
                record_cdc_reference_miss()
                _log.warning("cdc_sink_reference_miss", table=change.table)
                return "succeeded"
            except CdcMappingError as exc:
                _log.warning(
                    "cdc_sink_message_skipped",
                    table=change.table,
                    error="invalid_row",
                    reason=str(exc),
                )
                return "skipped"
            except Exception as exc:
                failures += 1
                _log.warning(
                    "cdc_sink_projection_failed",
                    table=change.table,
                    error=type(exc).__name__,
                )
                await self._pause(self._backoff_seconds(failures))
                continue
        return "stopped"

    def _apply_change(self, change: Change, *, allow_unknown_type: bool) -> None:
        after = change.after
        if after is None:  # pragma: no cover - parse_message guards this
            raise CdcMappingError("after is missing")

        table = change.table
        if table == "employees":
            self._writer.upsert_employee(decode_employee(after), change.commit_ts)
        elif table == "employments":
            self._writer.upsert_assignment(decode_assignment(after), change.commit_ts)
        elif table == "attendance_records":
            self._writer.upsert_attendance(decode_attendance(after), change.commit_ts)
        elif table == "overtime_requests":
            self._writer.upsert_overtime(decode_overtime(after), change.commit_ts)
        elif table == "leave_requests":
            fact = decode_leave(
                after, self._leave_types, allow_unknown_type=allow_unknown_type
            )
            if fact is not None:
                self._writer.upsert_leave(fact, change.commit_ts)
        elif table == "leave_types":
            self._leave_types.apply(decode_leave_type(after))
        else:  # pragma: no cover - CAPTURED_TABLES is the closed set
            raise CdcMappingError("table is not captured")

    def _warm_batch_references(self, values: Sequence[bytes | None]) -> None:
        for value in values:
            try:
                event = parse_message(value)
            except CdcMappingError:
                continue
            if (
                isinstance(event, Change)
                and event.table == "leave_types"
                and not event.dropped
                and event.after is not None
            ):
                try:
                    self._leave_types.apply(decode_leave_type(event.after))
                except CdcMappingError:
                    continue

    async def _flush_with_retry(self) -> bool:
        failures = 0
        while not self._stopping.is_set():
            try:
                self._writer.flush()
                return True
            except Exception as exc:
                failures += 1
                record_cdc_sink_error()
                _log.warning(
                    "cdc_sink_projection_failed",
                    error=type(exc).__name__,
                )
                await self._pause(self._backoff_seconds(failures))
        return False

    async def _ready_with_retry(self, evidence_ts: datetime) -> bool:
        failures = 0
        while not self._stopping.is_set():
            try:
                self._mark_ready_if_needed(evidence_ts)
                return True
            except Exception as exc:
                failures += 1
                record_cdc_sink_error()
                _log.warning(
                    "cdc_sink_readiness_failed",
                    error=type(exc).__name__,
                    operation="ready",
                )
                await self._pause(self._backoff_seconds(failures))
        return False

    def _mark_ready_if_needed(self, evidence_ts: datetime) -> None:
        if self._evidence_seen:
            return
        if self._fresh_group:
            self._writer.mark_ready()
            self._evidence_seen = True
            return

        state = self._writer.readiness()
        if state is None:
            return
        if state[0] == 1:
            self._evidence_seen = True
            return
        _, fenced_at = state
        if evidence_ts < fenced_at:
            return
        self._writer.mark_ready()
        self._evidence_seen = True

    async def _commit(self) -> bool:
        try:
            await self._source.commit()
            return True
        except Exception as exc:
            _log.warning("cdc_sink_commit_failed", error=type(exc).__name__)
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


__all__ = ["CdcProjectionWriter", "CdcSinkConsumer", "EventSource", "KafkaMessage"]
