from datetime import UTC, datetime
from uuid import UUID

import pytest

from app.domains.notifications.service import NotificationInboxService
from app.shared.identity import Identity, Role
from tests.unit.notifications.fakes import FakeNotificationRepository

TENANT_A = UUID("00000000-0000-4000-8000-00000000000a")
TENANT_B = UUID("00000000-0000-4000-8000-00000000000b")
USER = UUID("00000000-0000-4000-8000-000000000031")
EMPLOYEE = UUID("00000000-0000-4000-8000-000000000002")
OTHER = UUID("00000000-0000-4000-8000-000000000003")

NOW = datetime(2026, 10, 21, 9, 0, tzinfo=UTC)


def identity(
    tenant_id: UUID = TENANT_A,
    role: Role = Role.EMPLOYEE,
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
def repo() -> FakeNotificationRepository:
    return FakeNotificationRepository()


@pytest.fixture
def service(repo: FakeNotificationRepository) -> NotificationInboxService:
    return NotificationInboxService(repo)
