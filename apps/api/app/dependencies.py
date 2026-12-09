from datetime import UTC, date, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import Cookie, Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings, get_settings
from app.domains.attendance.service import (
    AttendanceService,
    BoardDetail,
    ShiftService,
)
from app.domains.documents.service import DocumentService
from app.domains.employees.service import EmployeeService
from app.domains.identity.credentials import SESSION_COOKIE_NAME
from app.domains.identity.schemas import User
from app.domains.identity.service import AuthService, UserService
from app.domains.leave.service import LeaveService
from app.domains.notifications.service import NotificationInboxService
from app.domains.organizations.service import (
    DepartmentService,
    LocationService,
    PositionService,
)
from app.domains.overtime.service import OvertimeService
from app.domains.payroll.repository import (
    AttendanceHoursPort,
    LeaveDaysPort,
    OvertimeHoursPort,
)
from app.domains.payroll.service import PayrollService
from app.domains.performance.service import (
    GoalService,
    ReviewService,
    SkillService,
)
from app.domains.realtime.service import RealtimeService
from app.domains.recruitment.service import RecruitmentService
from app.domains.reports.exceptions import ReportsUnavailableError
from app.domains.reports.service import ReportsService
from app.infrastructure.clickhouse.client import get_clickhouse_client
from app.infrastructure.clickhouse.reports import ClickhouseReportsRepository
from app.infrastructure.postgres.audit import PostgresAuditWriter
from app.infrastructure.postgres.employee_link import PostgresEmployeeLink
from app.infrastructure.postgres.employee_usage import PostgresEmployeeUsage
from app.infrastructure.postgres.engine import get_session_factory
from app.infrastructure.postgres.manager_scope import PostgresEmployeeScope
from app.infrastructure.postgres.outbox import PostgresEventOutbox
from app.infrastructure.postgres.payroll_facts import (
    PostgresAttendanceHoursPort,
    PostgresLeaveDaysPort,
    PostgresOvertimeHoursPort,
)
from app.infrastructure.postgres.recruitment_hire import PostgresEmployeeHirePort
from app.infrastructure.postgres.reference_labels import PostgresReferenceLabels
from app.infrastructure.postgres.repositories.attendance import (
    PostgresAttendanceRepository,
    PostgresShiftRepository,
)
from app.infrastructure.postgres.repositories.documents import (
    PostgresDocumentRepository,
)
from app.infrastructure.postgres.repositories.employees import (
    PostgresEmployeeRepository,
    PostgresEmploymentRepository,
)
from app.infrastructure.postgres.repositories.identity import (
    PostgresSessionRepository,
    PostgresUserRepository,
)
from app.infrastructure.postgres.repositories.leave import PostgresLeaveRepository
from app.infrastructure.postgres.repositories.notifications import (
    PostgresNotificationRepository,
)
from app.infrastructure.postgres.repositories.organizations import (
    PostgresDepartmentRepository,
    PostgresLocationRepository,
    PostgresPositionRepository,
)
from app.infrastructure.postgres.repositories.overtime import (
    PostgresOvertimeRepository,
)
from app.infrastructure.postgres.repositories.payroll import PostgresPayrollRepository
from app.infrastructure.postgres.repositories.performance import (
    PostgresPerformanceRepository,
)
from app.infrastructure.postgres.repositories.recruitment import (
    PostgresRecruitmentRepository,
)
from app.infrastructure.postgres.session import get_session
from app.infrastructure.redis.client import get_redis
from app.infrastructure.redis.streams import RedisPresenceStream
from app.infrastructure.storage.minio import get_document_storage
from app.shared.errors import UnauthenticatedError
from app.shared.identity import Identity

SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[AsyncSession, Depends(get_session, scope="function")]
SessionFactoryDep = Annotated[
    async_sessionmaker[AsyncSession], Depends(get_session_factory)
]


def _department_service(session: AsyncSession) -> DepartmentService:
    return DepartmentService(
        repo=PostgresDepartmentRepository(session),
        audit=PostgresAuditWriter(session),
        usage=PostgresEmployeeUsage(session),
    )


def get_department_service(session: SessionDep) -> DepartmentService:
    return _department_service(session)


def get_position_service(session: SessionDep) -> PositionService:
    return PositionService(
        repo=PostgresPositionRepository(session),
        audit=PostgresAuditWriter(session),
    )


def get_location_service(session: SessionDep) -> LocationService:
    return LocationService(
        repo=PostgresLocationRepository(session),
        audit=PostgresAuditWriter(session),
    )


def build_employee_service(session: AsyncSession) -> EmployeeService:
    audit = PostgresAuditWriter(session)
    return EmployeeService(
        repo=PostgresEmployeeRepository(session),
        employments=PostgresEmploymentRepository(session),
        departments=_department_service(session),
        positions=PositionService(
            repo=PostgresPositionRepository(session), audit=audit
        ),
        locations=LocationService(
            repo=PostgresLocationRepository(session), audit=audit
        ),
        audit=audit,
        outbox=PostgresEventOutbox(session, clock=_utc_now),
    )


def get_employee_service(session: SessionDep) -> EmployeeService:
    return build_employee_service(session)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def get_attendance_service(session: SessionDep) -> AttendanceService:
    return AttendanceService(
        repo=PostgresAttendanceRepository(session),
        shifts=PostgresShiftRepository(session),
        audit=PostgresAuditWriter(session),
        outbox=PostgresEventOutbox(session, clock=_utc_now),
    )


def get_leave_service(session: SessionDep) -> LeaveService:
    return LeaveService(
        repo=PostgresLeaveRepository(session),
        audit=PostgresAuditWriter(session),
        outbox=PostgresEventOutbox(session, clock=_utc_now),
    )


def get_overtime_service(session: SessionDep) -> OvertimeService:
    return OvertimeService(
        repo=PostgresOvertimeRepository(session),
        audit=PostgresAuditWriter(session),
        outbox=PostgresEventOutbox(session, clock=_utc_now),
    )


def get_document_service(session: SessionDep) -> DocumentService:
    return DocumentService(
        repo=PostgresDocumentRepository(session),
        storage=get_document_storage(),
        employees=PostgresEmployeeLink(session),
        scope=PostgresEmployeeScope(session),
        audit=PostgresAuditWriter(session),
        outbox=PostgresEventOutbox(session, clock=_utc_now),
    )


def get_goal_service(session: SessionDep) -> GoalService:
    return GoalService(
        repo=PostgresPerformanceRepository(session),
        scope=PostgresEmployeeScope(session),
        audit=PostgresAuditWriter(session),
        outbox=PostgresEventOutbox(session, clock=_utc_now),
    )


def get_review_service(session: SessionDep) -> ReviewService:
    return ReviewService(
        repo=PostgresPerformanceRepository(session),
        scope=PostgresEmployeeScope(session),
        audit=PostgresAuditWriter(session),
        outbox=PostgresEventOutbox(session, clock=_utc_now),
    )


def get_skill_service(session: SessionDep) -> SkillService:
    return SkillService(
        repo=PostgresPerformanceRepository(session),
        scope=PostgresEmployeeScope(session),
        audit=PostgresAuditWriter(session),
    )


def get_recruitment_service(session: SessionDep) -> RecruitmentService:
    audit = PostgresAuditWriter(session)
    return RecruitmentService(
        repo=PostgresRecruitmentRepository(session),
        audit=audit,
        outbox=PostgresEventOutbox(session, clock=_utc_now),
        departments=_department_service(session),
        positions=PositionService(
            repo=PostgresPositionRepository(session), audit=audit
        ),
        locations=LocationService(
            repo=PostgresLocationRepository(session), audit=audit
        ),
        hire=PostgresEmployeeHirePort(build_employee_service(session)),
    )


def get_payroll_service(
    session: SessionDep,
    overtime: "OvertimeHoursPortDep",
    attendance: "AttendanceHoursPortDep",
    leave_days: "LeaveDaysPortDep",
) -> PayrollService:
    return PayrollService(
        repo=PostgresPayrollRepository(session),
        audit=PostgresAuditWriter(session),
        outbox=PostgresEventOutbox(session, clock=_utc_now),
        overtime=overtime,
        attendance=attendance,
        leave_days=leave_days,
    )


def get_overtime_hours_port(session: SessionDep) -> OvertimeHoursPort:
    return PostgresOvertimeHoursPort(session)


def get_attendance_hours_port(session: SessionDep) -> AttendanceHoursPort:
    return PostgresAttendanceHoursPort(session)


def get_leave_days_port(session: SessionDep) -> LeaveDaysPort:
    return PostgresLeaveDaysPort(session)


def get_notification_inbox_service(session: SessionDep) -> NotificationInboxService:
    return NotificationInboxService(PostgresNotificationRepository(session))


def get_reports_service(session: SessionDep) -> ReportsService:
    try:
        client = get_clickhouse_client()
    except Exception as exc:  # noqa: BLE001 - the read side degrades to 503
        raise ReportsUnavailableError() from exc
    return ReportsService(
        repo=ClickhouseReportsRepository(client),
        labels=PostgresReferenceLabels(session),
        scope=PostgresEmployeeScope(session),
    )


def get_shift_service(session: SessionDep) -> ShiftService:
    audit = PostgresAuditWriter(session)
    return ShiftService(
        repo=PostgresShiftRepository(session),
        locations=LocationService(
            repo=PostgresLocationRepository(session), audit=audit
        ),
        audit=audit,
    )


class ShortLivedAttendanceBoard:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def board_detail(
        self, identity: Identity, board_date: date, now: datetime
    ) -> BoardDetail:
        async with self._session_factory() as session:
            return await get_attendance_service(session).board_detail(
                identity, board_date, now
            )

    async def visible_employee_scope(
        self, identity: Identity
    ) -> frozenset[UUID] | None:
        async with self._session_factory() as session:
            return await get_attendance_service(session).visible_employee_scope(
                identity
            )


def get_realtime_service(session: SessionDep) -> RealtimeService:
    return RealtimeService(
        attendance=get_attendance_service(session),
        stream=RedisPresenceStream(get_redis()),
    )


def get_realtime_stream_service(
    session_factory: SessionFactoryDep,
) -> RealtimeService:
    return RealtimeService(
        attendance=ShortLivedAttendanceBoard(session_factory),
        stream=RedisPresenceStream(get_redis()),
    )


def get_auth_service(session: SessionDep, settings: SettingsDep) -> AuthService:
    return AuthService(
        users=PostgresUserRepository(session),
        sessions=PostgresSessionRepository(session),
        audit=PostgresAuditWriter(session),
        session_ttl=timedelta(days=settings.session_ttl_days),
    )


def get_user_service(session: SessionDep) -> UserService:
    return UserService(
        users=PostgresUserRepository(session),
        sessions=PostgresSessionRepository(session),
        links=PostgresEmployeeLink(session),
        audit=PostgresAuditWriter(session),
    )


DepartmentServiceDep = Annotated[DepartmentService, Depends(get_department_service)]
PositionServiceDep = Annotated[PositionService, Depends(get_position_service)]
LocationServiceDep = Annotated[LocationService, Depends(get_location_service)]
EmployeeServiceDep = Annotated[EmployeeService, Depends(get_employee_service)]
AttendanceServiceDep = Annotated[AttendanceService, Depends(get_attendance_service)]
LeaveServiceDep = Annotated[LeaveService, Depends(get_leave_service)]
OvertimeServiceDep = Annotated[OvertimeService, Depends(get_overtime_service)]
DocumentServiceDep = Annotated[DocumentService, Depends(get_document_service)]
GoalServiceDep = Annotated[GoalService, Depends(get_goal_service)]
ReviewServiceDep = Annotated[ReviewService, Depends(get_review_service)]
SkillServiceDep = Annotated[SkillService, Depends(get_skill_service)]
RecruitmentServiceDep = Annotated[RecruitmentService, Depends(get_recruitment_service)]
PayrollServiceDep = Annotated[PayrollService, Depends(get_payroll_service)]
NotificationInboxServiceDep = Annotated[
    NotificationInboxService, Depends(get_notification_inbox_service)
]
ReportsServiceDep = Annotated[ReportsService, Depends(get_reports_service)]
OvertimeHoursPortDep = Annotated[OvertimeHoursPort, Depends(get_overtime_hours_port)]
AttendanceHoursPortDep = Annotated[
    AttendanceHoursPort, Depends(get_attendance_hours_port)
]
LeaveDaysPortDep = Annotated[LeaveDaysPort, Depends(get_leave_days_port)]
ShiftServiceDep = Annotated[ShiftService, Depends(get_shift_service)]
RealtimeServiceDep = Annotated[RealtimeService, Depends(get_realtime_service)]
RealtimeStreamServiceDep = Annotated[
    RealtimeService, Depends(get_realtime_stream_service)
]
AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
UserServiceDep = Annotated[UserService, Depends(get_user_service)]

SessionTokenDep = Annotated[str | None, Cookie(alias=SESSION_COOKIE_NAME)]


async def get_current_user(
    service: AuthServiceDep, token: SessionTokenDep = None
) -> User:
    return await service.me(token, datetime.now(UTC))


async def resolve_session_user_id(token: str | None, settings: Settings) -> UUID | None:
    if token is None:
        return None
    async with get_session_factory()() as session:
        user = await get_current_user(get_auth_service(session, settings), token)
        return user.id


CurrentUserDep = Annotated[User, Depends(get_current_user)]


def _identity_of(user: User) -> Identity:
    return Identity(
        tenant_id=user.tenant_id,
        actor_id=user.id,
        role=user.role,
        employee_id=user.employee_id,
    )


async def get_identity(user: CurrentUserDep) -> Identity:
    return _identity_of(user)


IdentityDep = Annotated[Identity, Depends(get_identity)]


async def get_socket_identity(
    settings: SettingsDep,
    session_factory: SessionFactoryDep,
    token: SessionTokenDep = None,
) -> Identity | None:
    if token is None:
        return None
    async with session_factory() as session:
        try:
            user = await get_current_user(get_auth_service(session, settings), token)
        except UnauthenticatedError:
            return None
        return _identity_of(user)


SocketIdentityDep = Annotated[Identity | None, Depends(get_socket_identity)]
