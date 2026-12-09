from datetime import UTC, datetime
from uuid import UUID

import pytest

from app.shared.identity import Identity, Role
from tests.unit.organizations.fakes import RecordingAuditWriter
from tests.unit.outbox.fakes import RecordingEventOutbox
from tests.unit.payroll.fakes import (
    FakeAttendanceHoursPort,
    FakeLeaveDaysPort,
    FakeOvertimeHoursPort,
    FakePayrollRepository,
)

TENANT_A = UUID("00000000-0000-4000-8000-00000000000a")
TENANT_B = UUID("00000000-0000-4000-8000-00000000000b")
USER = UUID("00000000-0000-4000-8000-000000000031")
EMPLOYEE = UUID("00000000-0000-4000-8000-000000000002")
OTHER = UUID("00000000-0000-4000-8000-000000000003")
MANAGER = UUID("00000000-0000-4000-8000-000000000004")

NOW = datetime(2026, 10, 21, 12, 0, tzinfo=UTC)
PERIOD = "2026-09"


def identity(
    tenant_id: UUID = TENANT_A,
    role: Role = Role.ADMIN,
    *,
    employee_id: UUID | None = EMPLOYEE,
    actor_id: UUID = USER,
) -> Identity:
    return Identity(
        tenant_id=tenant_id,
        actor_id=actor_id,
        role=role,
        employee_id=employee_id,
    )


@pytest.fixture
def payroll_repo() -> FakePayrollRepository:
    return FakePayrollRepository()


@pytest.fixture
def overtime() -> FakeOvertimeHoursPort:
    return FakeOvertimeHoursPort()


@pytest.fixture
def attendance() -> FakeAttendanceHoursPort:
    return FakeAttendanceHoursPort()


@pytest.fixture
def leave_days() -> FakeLeaveDaysPort:
    return FakeLeaveDaysPort()


@pytest.fixture
def audit() -> RecordingAuditWriter:
    return RecordingAuditWriter()


@pytest.fixture
def outbox() -> RecordingEventOutbox:
    return RecordingEventOutbox()
