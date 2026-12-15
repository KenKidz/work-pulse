import asyncio
import json
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any, Protocol

from app.domains.notifications.models import DeliverySummary, RenderedMessage
from app.domains.notifications.ports import RecipientDirectory
from app.domains.notifications.schemas import NotificationIntent, Recipient
from app.shared.logging import get_logger
from app.shared.telemetry import event_type_label, worker_unit
from workers.notifications.mapping import (
    is_known_event_type,
    is_trigger_envelope,
    map_envelope,
    resolve_recipient,
)
from workers.notifications.templates import render

_log = get_logger("notifications.consumer")

_MAX_BACKOFF_EXPONENT = 32


def _utc_now() -> datetime:
    return datetime.now(UTC)


class KafkaMessage(Protocol):
    value: bytes | None
    offset: int


class EventSource(Protocol):
    async def getmany(
        self, *, timeout_ms: int
    ) -> Mapping[Any, Sequence[KafkaMessage]]: ...

    async def commit(self, offsets: dict[Any, Any] | None = None) -> None: ...


class DeliveryService(Protocol):
    async def handle(
        self,
        intent: NotificationIntent,
        recipient: Recipient,
        message: RenderedMessage,
        now: datetime,
    ) -> DeliverySummary: ...


@dataclass(frozen=True, slots=True)
class NotificationUnit:
    directory: RecipientDirectory
    service: DeliveryService


class UnitFactory(Protocol):
    def __call__(self) -> AbstractAsyncContextManager[NotificationUnit]: ...


@dataclass(frozen=True, slots=True)
class _Prepared:
    intent: NotificationIntent
    recipient: Recipient
    message: RenderedMessage


class NotificationsConsumer:
    def __init__(
        self,
        source: EventSource,
        unit_factory: UnitFactory,
        *,
        poll_seconds: float,
        backoff_base: float,
        backoff_max: float,
        now: Callable[[], datetime] = _utc_now,
    ) -> None:
        if poll_seconds <= 0:
            raise ValueError("poll_seconds must be > 0")
        if backoff_base <= 0 or backoff_max < backoff_base:
            raise ValueError("backoff_max must be >= backoff_base > 0")
        self._source = source
        self._unit_factory = unit_factory
        self._poll_seconds = poll_seconds
        self._backoff_base = backoff_base
        self._backoff_max = backoff_max
        self._now = now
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
        async with worker_unit("notifications", event_type) as unit:
            if envelope is None:
                unit.mark_skipped()
                if not await self._commit(offsets):
                    unit.mark_failed("commit_failed")
                return

            intent = self._map(envelope)
            if intent is None:
                unit.mark_skipped()
                if not await self._commit(offsets):
                    unit.mark_failed("commit_failed")
                return

            outcome = await self._deliver(intent, offsets)
            if outcome in ("skipped", "stopped"):
                unit.mark_skipped()
            elif outcome == "failed":
                unit.mark_failed("delivery_failed")

    async def _deliver(
        self, intent: NotificationIntent, offsets: dict[Any, int] | None = None
    ) -> str:
        failures = 0
        while not self._stopping.is_set():
            try:
                prepared: _Prepared | None = None
                async with self._unit_factory() as unit:
                    prepared = await self._prepare(intent, unit.directory)
                    if prepared is not None:
                        summary = await unit.service.handle(
                            prepared.intent,
                            prepared.recipient,
                            prepared.message,
                            self._now(),
                        )
                        if not summary.terminal:
                            raise RuntimeError("delivery summary is not terminal")
                if not await self._commit(offsets):
                    return "failed"
                return "succeeded" if prepared is not None else "skipped"
            except Exception as exc:
                failures += 1
                _log.warning(
                    "consumer_handle_failed",
                    event_id=intent.event_id,
                    error=type(exc).__name__,
                )
                await self._pause(self._backoff_seconds(failures))
        return "failed" if failures else "stopped"

    async def _prepare(
        self, intent: NotificationIntent, directory: RecipientDirectory
    ) -> _Prepared | None:
        facts = await directory.subject_facts(
            intent.tenant_id, intent.content.subject_employee_id
        )
        if facts is None:
            _log.warning(
                "consumer_message_skipped",
                event_id=intent.event_id,
                error="unknown_subject",
            )
            return None

        recipient_employee_id = resolve_recipient(intent, facts)
        if recipient_employee_id is None:
            _log.warning(
                "consumer_message_skipped",
                event_id=intent.event_id,
                error="no_manager",
                kind=intent.kind.value,
            )
            return None

        recipient = await directory.recipient(intent.tenant_id, recipient_employee_id)
        if recipient is None:
            _log.warning(
                "consumer_message_skipped",
                event_id=intent.event_id,
                error="no_linked_account",
                kind=intent.kind.value,
                employee_id=str(recipient_employee_id),
            )
            return None

        actor_name = None
        decided_by = intent.content.decided_by
        if decided_by is not None:
            actor_name = await directory.actor_display_name(
                intent.tenant_id, decided_by
            )

        try:
            message = render(
                intent,
                subject_name=facts.display_name,
                recipient_name=recipient.display_name,
                actor_name=actor_name,
            )
        except ValueError:
            _log.warning(
                "consumer_message_skipped",
                event_id=intent.event_id,
                error="invalid_content",
            )
            return None

        return _Prepared(
            intent=replace(intent, recipient_employee_id=recipient_employee_id),
            recipient=recipient,
            message=message,
        )

    def _map(self, envelope: Mapping[str, Any]) -> NotificationIntent | None:
        intent = map_envelope(envelope)
        if intent is not None:
            return intent
        if is_trigger_envelope(envelope):
            _log.warning(
                "consumer_message_skipped",
                event_id=_event_id(envelope),
                error="invalid_envelope",
            )
        elif not is_known_event_type(envelope.get("event_type")):
            _log.warning(
                "consumer_message_skipped",
                event_id=_event_id(envelope),
                error="unknown_event_type",
            )
        return None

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
        _log.warning(
            "consumer_message_skipped",
            error="malformed_envelope",
            error_type=type(exc).__name__,
        )
        return None
    if not isinstance(envelope, dict):
        _log.warning(
            "consumer_message_skipped",
            error="malformed_envelope",
            error_type=type(envelope).__name__,
        )
        return None
    return envelope


def _event_id(envelope: Mapping[str, Any]) -> str | None:
    event_id = envelope.get("event_id")
    return event_id if isinstance(event_id, str) else None
