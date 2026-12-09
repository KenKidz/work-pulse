from datetime import UTC, datetime, time

import pytest

from app.domains.attendance.schemas import CheckOutRequest
from app.domains.attendance.service import AttendanceService
from app.domains.employees.exceptions import EmployeeNotFoundError
from tests.unit.attendance.conftest import (
    check_in,
    identity,
    seed_employee,
    seed_record,
    seed_shift,
)
from tests.unit.attendance.fakes import FakeAttendanceRepo, FakeShiftRepo
from tests.unit.organizations.fakes import RecordingAuditWriter
from tests.unit.outbox.fakes import RecordingEventOutbox

EARLY = datetime(2026, 9, 24, 1, 0, tzinfo=UTC)
LATE_30 = datetime(2026, 9, 24, 2, 40, tzinfo=UTC)
EVENING = datetime(2026, 9, 24, 10, 0, tzinfo=UTC)


async def test_on_time_check_in_appends_only_checked_in(
    service: AttendanceService,
    attendance_repo: FakeAttendanceRepo,
    outbox: RecordingEventOutbox,
) -> None:
    seed_employee(attendance_repo)

    mutation = await check_in(service, now=EARLY)

    assert [env["event_type"] for env in outbox.envelopes] == ["attendance.checked_in"]
    assert outbox.envelopes == list(mutation.events)


async def test_late_check_in_appends_checked_in_then_late(
    service: AttendanceService,
    attendance_repo: FakeAttendanceRepo,
    shift_repo: FakeShiftRepo,
    outbox: RecordingEventOutbox,
) -> None:
    seed_employee(attendance_repo)
    await seed_shift(shift_repo, start_time=time(9, 0), grace_minutes=10)

    mutation = await check_in(service, now=LATE_30)

    assert [env["event_type"] for env in outbox.envelopes] == [
        "attendance.checked_in",
        "attendance.late",
    ]
    assert outbox.envelopes == list(mutation.events)
    assert outbox.envelopes[1]["data"]["minutes_late"] == 30


async def test_check_out_appends_checked_out(
    service: AttendanceService,
    attendance_repo: FakeAttendanceRepo,
    outbox: RecordingEventOutbox,
) -> None:
    seed_employee(attendance_repo)
    record = await seed_record(attendance_repo, checked_in_at=EARLY)

    mutation = await service.check_out(
        identity(), record.id, CheckOutRequest(), EVENING
    )

    assert [env["event_type"] for env in outbox.envelopes] == ["attendance.checked_out"]
    assert outbox.envelopes == list(mutation.events)
    assert (
        outbox.envelopes[0]["data"]["duration_minutes"]
        == mutation.record.duration_minutes
    )


async def test_rejected_check_in_appends_nothing(
    service: AttendanceService, outbox: RecordingEventOutbox
) -> None:
    with pytest.raises(EmployeeNotFoundError):
        await check_in(service)

    assert outbox.envelopes == []


async def test_outbox_failure_propagates_before_audit(
    attendance_repo: FakeAttendanceRepo,
    shift_repo: FakeShiftRepo,
    audit: RecordingAuditWriter,
) -> None:
    seed_employee(attendance_repo)
    failing = RecordingEventOutbox(error=RuntimeError("outbox unavailable"))
    service = AttendanceService(
        repo=attendance_repo,
        shifts=shift_repo,
        audit=audit,
        outbox=failing,
    )

    with pytest.raises(RuntimeError, match="outbox unavailable"):
        await check_in(service)

    assert [env["event_type"] for env in failing.envelopes] == ["attendance.checked_in"]
    assert audit.entries == []
