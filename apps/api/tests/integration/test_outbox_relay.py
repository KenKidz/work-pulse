import asyncio
import json
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from typing import Any, cast
from uuid import UUID

import pytest
from aiokafka import AIOKafkaConsumer
from aiokafka.structs import ConsumerRecord
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1 import attendance as attendance_api
from app.config import get_settings
from app.domains.employees.schemas import EmployeeStatus, EmploymentType
from app.infrastructure.postgres.engine import get_session_factory
from app.infrastructure.postgres.models_outbox import EventOutboxRow
from app.infrastructure.postgres.outbox import PostgresOutboxRepository
from app.infrastructure.postgres.repositories.employees import (
    PostgresEmployeeRepository,
)
from tests.conftest import TEST_KAFKA_BOOTSTRAP_SERVERS
from tests.integration.conftest import (
    ACTOR,
    TENANT_A,
    ClientFactory,
    create_org_refs,
)
from workers.relay.publisher import KafkaEnvelopePublisher
from workers.relay.relay import OutboxRelay

KAFKA_BOOTSTRAP = TEST_KAFKA_BOOTSTRAP_SERVERS
TOPIC = get_settings().kafka_events_topic
DEAD_BOOTSTRAP = "127.0.0.1:1"
CLOCK = datetime(2026, 9, 24, 11, 0, tzinfo=UTC)
SHIFT_PAYLOAD = {
    "name": "Always past",
    "start_time": "00:00",
    "end_time": "23:59",
    "grace_minutes": 0,
}


def _utc_now() -> datetime:
    return datetime.now(UTC)


async def _seed_actor(session: AsyncSession, refs: tuple[str, str, str]) -> None:
    await PostgresEmployeeRepository(session).add(
        TENANT_A,
        ACTOR,
        employee_code="EMP-00009",
        first_name="Actor",
        last_name="Self",
        email="self@example.test",
        phone=None,
        department_id=UUID(refs[0]),
        position_id=UUID(refs[1]),
        location_id=UUID(refs[2]),
        manager_id=None,
        employment_type=EmploymentType.FULL_TIME,
        status=EmployeeStatus.ACTIVE,
        hired_at=date(2026, 1, 5),
    )


async def _check_in_pair(client_factory: ClientFactory, session: AsyncSession) -> None:
    async with client_factory() as admin:
        refs = await create_org_refs(admin)
    await _seed_actor(session, refs)

    async with client_factory() as client:
        opened_response = await client.post(
            "/api/v1/attendance/check-ins", json={"work_mode": "onsite"}
        )
        assert opened_response.status_code == 201
        opened = opened_response.json()
        closed = await client.post(
            f"/api/v1/attendance/records/{opened['id']}/check-out", json={}
        )
        assert closed.status_code == 200

    await session.commit()


async def _load_rows() -> list[EventOutboxRow]:
    async with get_session_factory()() as fresh:
        result = await fresh.execute(select(EventOutboxRow).order_by(EventOutboxRow.id))
        return list(result.scalars().all())


async def _unpublished_count() -> int:
    async with get_session_factory()() as fresh:
        stmt = (
            select(func.count())
            .select_from(EventOutboxRow)
            .where(EventOutboxRow.published_at.is_(None))
        )
        return (await fresh.execute(stmt)).scalar_one()


async def _failed_count() -> int:
    async with get_session_factory()() as fresh:
        stmt = (
            select(func.count())
            .select_from(EventOutboxRow)
            .where(EventOutboxRow.last_error.is_not(None))
        )
        return (await fresh.execute(stmt)).scalar_one()


async def _no_unpublished_rows() -> bool:
    return await _unpublished_count() == 0


async def _one_failed_row() -> bool:
    return await _failed_count() >= 1


def _make_publisher(
    *, bootstrap_servers: str = KAFKA_BOOTSTRAP, request_timeout_ms: int = 10_000
) -> KafkaEnvelopePublisher:
    return KafkaEnvelopePublisher(
        bootstrap_servers=bootstrap_servers,
        topic=TOPIC,
        request_timeout_ms=request_timeout_ms,
    )


def _make_relay(publisher: KafkaEnvelopePublisher) -> OutboxRelay:
    return OutboxRelay(
        get_session_factory(),
        PostgresOutboxRepository,
        publisher,
        batch_size=100,
        poll_seconds=0.05,
        backoff_base=0.05,
        backoff_max=0.2,
        clock=_utc_now,
    )


async def _wait_until(
    condition: Callable[[], Awaitable[bool]],
    *,
    relay_task: asyncio.Task[None],
    timeout: float,
) -> None:
    try:
        async with asyncio.timeout(timeout):
            while not await condition():
                if relay_task.done():
                    await relay_task
                    raise AssertionError("the relay exited on its own")
                await asyncio.sleep(0.05)
    except TimeoutError:
        raise AssertionError("timed out waiting for the relay") from None


async def _run_until_drained(relay: OutboxRelay, *, timeout: float = 30.0) -> None:
    relay_task = asyncio.create_task(relay.run())
    try:
        await _wait_until(_no_unpublished_rows, relay_task=relay_task, timeout=timeout)
    finally:
        relay.stop()
        await relay_task


@asynccontextmanager
async def _consumer_at_topic_end() -> AsyncIterator[AIOKafkaConsumer]:
    consumer = AIOKafkaConsumer(
        TOPIC,
        bootstrap_servers=KAFKA_BOOTSTRAP,
        auto_offset_reset="latest",
    )
    await consumer.start()
    try:
        await consumer.seek_to_end()
        yield consumer
    finally:
        await consumer.stop()


async def _collect_records(
    consumer: AIOKafkaConsumer, *, count: int, timeout: float = 15.0
) -> list[ConsumerRecord]:
    records: list[ConsumerRecord] = []
    deadline = time.monotonic() + timeout
    while len(records) < count and time.monotonic() < deadline:
        batches = await consumer.getmany(timeout_ms=250)
        for batch in batches.values():
            records.extend(batch)
    if len(records) == count:
        extra = await consumer.getmany(timeout_ms=500)
        assert sum(len(batch) for batch in extra.values()) == 0
    return records


def _payload_of(record: ConsumerRecord) -> dict[str, Any]:
    assert record.value is not None
    return cast(dict[str, Any], json.loads(record.value))


def _assert_records_match_rows(
    records: list[ConsumerRecord], rows: list[EventOutboxRow]
) -> None:
    by_event_id = {row.event_id: row for row in rows}
    assert {_payload_of(record)["event_id"] for record in records} == set(by_event_id)
    for record in records:
        payload = _payload_of(record)
        stored = by_event_id[str(payload["event_id"])]
        assert record.topic == TOPIC
        key = stored.payload["data"]["employee_id"].encode("utf-8")
        assert record.key == key
        assert payload == stored.payload


def _payload_strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _payload_strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _payload_strings(item)


def _assert_no_payload_echo(error: str, payload: dict[str, Any]) -> None:
    for leaf in _payload_strings(payload):
        if len(leaf) < 3:
            continue
        assert leaf not in error
        assert json.dumps(leaf)[1:-1] not in error


async def test_committed_rows_reach_the_topic_unchanged_and_are_marked(
    client_factory: ClientFactory, session: AsyncSession
) -> None:
    await _check_in_pair(client_factory, session)

    rows = await _load_rows()
    assert [row.event_type for row in rows] == [
        "attendance.checked_in",
        "attendance.checked_out",
    ]

    publisher = _make_publisher()
    await publisher.start()
    try:
        async with _consumer_at_topic_end() as consumer:
            await _run_until_drained(_make_relay(publisher))
            records = await _collect_records(consumer, count=len(rows))
    finally:
        await publisher.stop()

    assert len(records) == len(rows)
    _assert_records_match_rows(records, rows)

    marked = await _load_rows()
    for row in marked:
        assert row.published_at is not None
        assert row.attempts == 1
        assert row.last_error is None


async def test_late_check_in_pair_lands_in_order_on_one_partition(
    client_factory: ClientFactory,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with client_factory() as admin:
        refs = await create_org_refs(admin)
        shift = await admin.post("/api/v1/shifts", json=SHIFT_PAYLOAD)
        assert shift.status_code == 201
    await _seed_actor(session, refs)

    monkeypatch.setattr(attendance_api, "_now", lambda: CLOCK)
    async with client_factory() as client:
        response = await client.post(
            "/api/v1/attendance/check-ins", json={"work_mode": "onsite"}
        )
    assert response.status_code == 201
    assert response.json()["late"] is True
    await session.commit()

    rows = await _load_rows()
    assert [row.event_type for row in rows] == [
        "attendance.checked_in",
        "attendance.late",
    ]

    publisher = _make_publisher()
    await publisher.start()
    try:
        async with _consumer_at_topic_end() as consumer:
            await _run_until_drained(_make_relay(publisher))
            records = await _collect_records(consumer, count=2)
    finally:
        await publisher.stop()

    assert len(records) == 2
    first, second = sorted(records, key=lambda record: record.offset)
    employee_key = rows[0].payload["data"]["employee_id"].encode("utf-8")
    assert [record.key for record in (first, second)] == [employee_key, employee_key]
    assert first.partition == second.partition
    assert first.offset < second.offset
    assert [_payload_of(record)["event_type"] for record in (first, second)] == [
        "attendance.checked_in",
        "attendance.late",
    ]
    assert [_payload_of(record)["event_id"] for record in (first, second)] == [
        row.event_id for row in rows
    ]


async def test_dead_broker_bookkeeps_failures_without_touching_the_write_path(
    client_factory: ClientFactory, session: AsyncSession
) -> None:
    await _check_in_pair(client_factory, session)

    dead = _make_publisher(bootstrap_servers=DEAD_BOOTSTRAP, request_timeout_ms=1000)
    await dead.start()
    relay = _make_relay(dead)
    relay_task = asyncio.create_task(relay.run())
    try:
        await _wait_until(_one_failed_row, relay_task=relay_task, timeout=60.0)

        async with client_factory() as client:
            response = await client.post(
                "/api/v1/attendance/check-ins", json={"work_mode": "onsite"}
            )
        assert response.status_code == 201
        await session.commit()
    finally:
        relay.stop()
        await relay_task
        await dead.stop()

    rows = await _load_rows()
    assert [row.event_type for row in rows] == [
        "attendance.checked_in",
        "attendance.checked_out",
        "attendance.checked_in",
    ]
    assert all(row.published_at is None for row in rows)
    failed, untouched, pending = rows
    assert failed.attempts >= 1
    assert failed.last_error is not None
    assert failed.last_error.startswith("KafkaConnectionError")
    _assert_no_payload_echo(failed.last_error, failed.payload)
    assert (untouched.attempts, untouched.last_error) == (0, None)
    assert (pending.attempts, pending.last_error) == (0, None)

    recovered_ids = {row.event_id for row in rows}
    publisher = _make_publisher()
    await publisher.start()
    try:
        async with _consumer_at_topic_end() as consumer:
            await _run_until_drained(_make_relay(publisher))
            records = await _collect_records(consumer, count=len(rows))
    finally:
        await publisher.stop()

    assert len(records) == len(rows)
    assert {_payload_of(record)["event_id"] for record in records} == recovered_ids

    marked = await _load_rows()
    assert all(row.published_at is not None for row in marked)
    assert marked[0].attempts >= 2
    assert (marked[1].attempts, marked[2].attempts) == (1, 1)


async def test_crash_between_broker_ack_and_mark_republishes_the_same_event_id(
    client_factory: ClientFactory,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with client_factory() as admin:
        refs = await create_org_refs(admin)
    await _seed_actor(session, refs)
    async with client_factory() as client:
        response = await client.post(
            "/api/v1/attendance/check-ins", json={"work_mode": "onsite"}
        )
    assert response.status_code == 201
    await session.commit()
    (row,) = await _load_rows()

    original_mark = PostgresOutboxRepository.mark_published
    crashed = {"armed": True}

    async def _mark_crashes_once(
        self: PostgresOutboxRepository, row_id: UUID, at: datetime
    ) -> None:
        if crashed["armed"]:
            crashed["armed"] = False
            raise RuntimeError("simulated crash between broker ack and mark")
        await original_mark(self, row_id, at)

    monkeypatch.setattr(PostgresOutboxRepository, "mark_published", _mark_crashes_once)

    publisher = _make_publisher()
    await publisher.start()
    try:
        async with _consumer_at_topic_end() as consumer:
            relay_task = asyncio.create_task(_make_relay(publisher).run())
            with pytest.raises(RuntimeError, match="simulated crash"):
                async with asyncio.timeout(30.0):
                    await relay_task

            (after_crash,) = await _load_rows()
            assert after_crash.published_at is None
            assert after_crash.attempts == 0
            first = await _collect_records(consumer, count=1)
            assert [_payload_of(record)["event_id"] for record in first] == [
                row.event_id
            ]

            await _run_until_drained(_make_relay(publisher))
            second = await _collect_records(consumer, count=1)
    finally:
        await publisher.stop()

    assert len(first) == len(second) == 1
    assert second[0].partition == first[0].partition
    assert second[0].offset > first[0].offset
    assert _payload_of(second[0]) == _payload_of(first[0])
    assert [_payload_of(record)["event_id"] for record in first + second] == [
        row.event_id,
        row.event_id,
    ]

    (recovered,) = await _load_rows()
    assert recovered.published_at is not None
    assert recovered.attempts == 1
