from collections.abc import AsyncIterator, Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import anyio
import boto3
import pytest
from alembic.config import Config
from botocore.config import Config as BotoConfig
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from alembic import command
from app.config import get_settings
from app.dependencies import (
    get_attendance_hours_port,
    get_identity,
    get_leave_days_port,
    get_overtime_hours_port,
)
from app.domains.employees.service import EmployeeService
from app.domains.notifications.service import NotificationService
from app.domains.organizations.service import (
    DepartmentService,
    LocationService,
    PositionService,
)
from app.domains.payroll.service import PayrollService
from app.infrastructure.postgres.audit import PostgresAuditWriter
from app.infrastructure.postgres.employee_usage import PostgresEmployeeUsage
from app.infrastructure.postgres.engine import (
    dispose_engine,
    get_engine,
    get_session_factory,
)
from app.infrastructure.postgres.outbox import PostgresEventOutbox
from app.infrastructure.postgres.recipient_directory import (
    PostgresRecipientDirectory,
)
from app.infrastructure.postgres.repositories.employees import (
    PostgresEmployeeRepository,
    PostgresEmploymentRepository,
)
from app.infrastructure.postgres.repositories.notifications import (
    PostgresNotificationRepository,
)
from app.infrastructure.postgres.repositories.organizations import (
    PostgresDepartmentRepository,
    PostgresLocationRepository,
    PostgresPositionRepository,
)
from app.infrastructure.postgres.repositories.payroll import (
    PostgresPayrollRepository,
)
from app.infrastructure.postgres.session import get_session
from app.infrastructure.redis.client import dispose_redis
from app.main import app
from app.shared.identity import Identity, Role
from tests.conftest import TEST_DATABASE_URL
from tests.unit.notifications.fakes import (
    RecordingEmailSender,
    RecordingSlackSender,
    RecordingSleeper,
)
from tests.unit.payroll.fakes import (
    FakeAttendanceHoursPort,
    FakeLeaveDaysPort,
    FakeOvertimeHoursPort,
)

API_DIR = Path(__file__).resolve().parents[2]

TENANT_A = UUID("00000000-0000-4000-8000-00000000000a")
TENANT_B = UUID("00000000-0000-4000-8000-00000000000b")
USER = UUID("00000000-0000-4000-8000-000000000031")
ACTOR = UUID("00000000-0000-4000-8000-000000000002")

PINNED_USER_KEYS = {
    "id",
    "tenant_id",
    "email",
    "role",
    "employee_id",
    "active",
    "created_at",
    "updated_at",
}

ALL_TABLES = (
    "payslip_deduction_lines, payslips, payroll_timesheets, payroll_bonuses, "
    "payroll_runs, salary_records, payroll_deduction_lines, payroll_configs, "
    "notification_deliveries, notifications, "
    "leave_balances, leave_requests, leave_types, overtime_requests, "
    "interviews, candidates, jobs, "
    "performance_review_feedback, performance_review_providers, "
    "performance_reviews, performance_employee_skills, performance_skills, "
    "performance_goals, document, "
    "audit_entries, departments, positions, locations, employees, employments, "
    "shifts, attendance_records, users, sessions, event_outbox"
)

ClientFactory = Callable[..., AsyncClient]


def identity(
    tenant: UUID = TENANT_A,
    role: Role = Role.ADMIN,
    *,
    user_id: UUID = USER,
    employee_id: UUID | None = ACTOR,
) -> Identity:
    return Identity(
        tenant_id=tenant,
        actor_id=user_id,
        role=role,
        employee_id=employee_id,
    )


DEFAULT_IDENTITY = identity()


def _utc_now() -> datetime:
    return datetime.now(UTC)


def alembic_config(database_url: str) -> Config:
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", database_url)
    return cfg


@pytest.fixture(scope="session", autouse=True)
def _migrate_schema() -> Iterator[None]:
    command.upgrade(alembic_config(TEST_DATABASE_URL), "head")
    yield


@pytest.fixture(scope="session", autouse=True)
async def _engine_lifecycle() -> AsyncIterator[None]:
    yield
    await dispose_engine()


@pytest.fixture(scope="session", autouse=True)
async def _redis_lifecycle() -> AsyncIterator[None]:
    yield
    await dispose_redis()


@pytest.fixture(autouse=True)
async def _truncate_tables() -> AsyncIterator[None]:
    yield
    async with get_engine().begin() as conn:
        await conn.execute(text(f"TRUNCATE {ALL_TABLES} CASCADE"))


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    async with get_session_factory()() as test_session:
        yield test_session
        await test_session.rollback()


@pytest.fixture
async def department_service(session: AsyncSession) -> DepartmentService:
    return DepartmentService(
        repo=PostgresDepartmentRepository(session),
        audit=PostgresAuditWriter(session),
        usage=PostgresEmployeeUsage(session),
    )


@pytest.fixture
async def position_service(session: AsyncSession) -> PositionService:
    return PositionService(
        repo=PostgresPositionRepository(session),
        audit=PostgresAuditWriter(session),
    )


@pytest.fixture
async def location_service(session: AsyncSession) -> LocationService:
    return LocationService(
        repo=PostgresLocationRepository(session),
        audit=PostgresAuditWriter(session),
    )


@pytest.fixture
async def employee_service(session: AsyncSession) -> EmployeeService:
    audit = PostgresAuditWriter(session)
    return EmployeeService(
        repo=PostgresEmployeeRepository(session),
        employments=PostgresEmploymentRepository(session),
        departments=DepartmentService(
            repo=PostgresDepartmentRepository(session),
            audit=audit,
            usage=PostgresEmployeeUsage(session),
        ),
        positions=PositionService(
            repo=PostgresPositionRepository(session), audit=audit
        ),
        locations=LocationService(
            repo=PostgresLocationRepository(session), audit=audit
        ),
        audit=audit,
        outbox=PostgresEventOutbox(session, clock=_utc_now),
    )


@pytest.fixture
async def notification_repository(
    session: AsyncSession,
) -> PostgresNotificationRepository:
    return PostgresNotificationRepository(session)


@pytest.fixture
async def recipient_directory(session: AsyncSession) -> PostgresRecipientDirectory:
    return PostgresRecipientDirectory(session)


@pytest.fixture
def email_sender() -> RecordingEmailSender:
    return RecordingEmailSender()


@pytest.fixture
def slack_sender() -> RecordingSlackSender:
    return RecordingSlackSender()


@pytest.fixture
async def notification_service(
    session: AsyncSession,
    notification_repository: PostgresNotificationRepository,
    email_sender: RecordingEmailSender,
    slack_sender: RecordingSlackSender,
) -> NotificationService:
    return NotificationService(
        repo=notification_repository,
        email_sender=email_sender,
        slack_sender=slack_sender,
        commit=session.commit,
        sleep=RecordingSleeper(),
        backoff_base_seconds=0.0,
    )


@pytest.fixture
def payroll_overtime() -> FakeOvertimeHoursPort:
    return FakeOvertimeHoursPort()


@pytest.fixture
def payroll_attendance() -> FakeAttendanceHoursPort:
    return FakeAttendanceHoursPort()


@pytest.fixture
def payroll_leave_days() -> FakeLeaveDaysPort:
    return FakeLeaveDaysPort()


@pytest.fixture
def payroll_seams(
    payroll_overtime: FakeOvertimeHoursPort,
    payroll_attendance: FakeAttendanceHoursPort,
    payroll_leave_days: FakeLeaveDaysPort,
) -> Iterator[
    tuple[
        FakeOvertimeHoursPort,
        FakeAttendanceHoursPort,
        FakeLeaveDaysPort,
    ]
]:
    app.dependency_overrides[get_overtime_hours_port] = lambda: payroll_overtime
    app.dependency_overrides[get_attendance_hours_port] = lambda: payroll_attendance
    app.dependency_overrides[get_leave_days_port] = lambda: payroll_leave_days
    yield payroll_overtime, payroll_attendance, payroll_leave_days
    app.dependency_overrides.pop(get_overtime_hours_port, None)
    app.dependency_overrides.pop(get_attendance_hours_port, None)
    app.dependency_overrides.pop(get_leave_days_port, None)


@pytest.fixture
async def payroll_service(
    session: AsyncSession,
    payroll_overtime: FakeOvertimeHoursPort,
    payroll_attendance: FakeAttendanceHoursPort,
    payroll_leave_days: FakeLeaveDaysPort,
) -> PayrollService:
    return PayrollService(
        repo=PostgresPayrollRepository(session),
        audit=PostgresAuditWriter(session),
        outbox=PostgresEventOutbox(session, clock=_utc_now),
        overtime=payroll_overtime,
        attendance=payroll_attendance,
        leave_days=payroll_leave_days,
    )


async def create_org_refs(
    client: AsyncClient, *, suffix: str = ""
) -> tuple[str, str, str]:
    department = (
        await client.post("/api/v1/departments", json={"name": f"Engineering{suffix}"})
    ).json()
    position = (
        await client.post("/api/v1/positions", json={"title": f"Engineer{suffix}"})
    ).json()
    location = (
        await client.post(
            "/api/v1/locations", json={"name": f"HQ{suffix}", "timezone": "UTC"}
        )
    ).json()
    return department["id"], position["id"], location["id"]


def employee_payload(
    refs: tuple[str, str, str],
    *,
    first_name: str = "Ada",
    last_name: str = "Lovelace",
    email: str = "ada@example.test",
    manager_id: str | None = None,
    employee_code: str | None = None,
    hired_at: str = "2026-01-05",
    **extra: object,
) -> dict[str, object]:
    department_id, position_id, location_id = refs
    payload: dict[str, object] = {
        "first_name": first_name,
        "last_name": last_name,
        "email": email,
        "department_id": department_id,
        "position_id": position_id,
        "location_id": location_id,
        "employment_type": "full_time",
        "hired_at": hired_at,
    }
    if manager_id is not None:
        payload["manager_id"] = manager_id
    if employee_code is not None:
        payload["employee_code"] = employee_code
    payload.update(extra)
    return payload


@pytest.fixture
async def client_factory(session: AsyncSession) -> AsyncIterator[ClientFactory]:

    async def _override_get_session() -> AsyncIterator[AsyncSession]:
        yield session

    app.dependency_overrides[get_session] = _override_get_session

    def factory(identity: Identity | None = DEFAULT_IDENTITY) -> AsyncClient:
        if identity is None:
            app.dependency_overrides.pop(get_identity, None)
        else:
            app.dependency_overrides[get_identity] = lambda: identity
        return AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        )

    try:
        yield factory
    finally:
        app.dependency_overrides.clear()


def _document_bucket_client() -> Any:
    settings = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=settings.storage_endpoint,
        aws_access_key_id=settings.storage_access_key,
        aws_secret_access_key=settings.storage_secret_key,
        region_name="us-east-1",
        use_ssl=settings.storage_endpoint.lower().startswith("https://"),
        config=BotoConfig(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def _purge_document_bucket(client: Any) -> None:
    bucket = get_settings().storage_bucket
    while True:
        listed = client.list_objects_v2(Bucket=bucket)
        keys = [{"Key": item["Key"]} for item in listed.get("Contents", [])]
        if not keys:
            return
        client.delete_objects(Bucket=bucket, Delete={"Objects": keys})


@pytest.fixture
async def document_bucket() -> AsyncIterator[Any]:
    client = _document_bucket_client()
    await anyio.to_thread.run_sync(_purge_document_bucket, client)
    try:
        yield client
    finally:
        await anyio.to_thread.run_sync(_purge_document_bucket, client)
