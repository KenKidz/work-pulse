from datetime import UTC, datetime
from uuid import UUID

import pytest

from app.domains.performance.repository import EmployeeFacts
from app.shared.identity import Identity, Role
from tests.unit.organizations.fakes import RecordingAuditWriter
from tests.unit.outbox.fakes import RecordingEventOutbox
from tests.unit.performance.fakes import FakeEmployeeScope, FakePerformanceRepo

TENANT_A = UUID("00000000-0000-4000-8000-00000000000a")
TENANT_B = UUID("00000000-0000-4000-8000-00000000000b")
USER = UUID("00000000-0000-4000-8000-000000000031")
EMPLOYEE = UUID("00000000-0000-4000-8000-000000000002")
MANAGER = UUID("00000000-0000-4000-8000-000000000003")
REPORT = UUID("00000000-0000-4000-8000-000000000004")
PEER = UUID("00000000-0000-4000-8000-000000000005")
OTHER = UUID("00000000-0000-4000-8000-000000000006")

NOW = datetime(2026, 10, 26, 12, 0, tzinfo=UTC)


def identity(
    tenant_id: UUID = TENANT_A,
    role: Role = Role.HR,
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
def audit() -> RecordingAuditWriter:
    return RecordingAuditWriter()


@pytest.fixture
def repo() -> FakePerformanceRepo:
    return FakePerformanceRepo()


@pytest.fixture
def scope(repo: FakePerformanceRepo) -> FakeEmployeeScope:
    return FakeEmployeeScope(repo.employees)


@pytest.fixture
def outbox() -> RecordingEventOutbox:
    return RecordingEventOutbox()


def seed_employee(
    repo: FakePerformanceRepo,
    *,
    employee_id: UUID = EMPLOYEE,
    tenant_id: UUID = TENANT_A,
    active: bool = True,
    manager_id: UUID | None = None,
) -> EmployeeFacts:
    facts = EmployeeFacts(id=employee_id, active=active, manager_id=manager_id)
    repo.employees[(tenant_id, employee_id)] = facts
    return facts
