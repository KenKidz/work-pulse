from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from uuid_utils.compat import uuid7

from app.domains.attendance.events import (
    attendance_checked_in,
    attendance_checked_out,
    attendance_late,
)
from app.domains.attendance.exceptions import (
    AttendanceAlreadyCheckedInError,
    AttendanceNotOpenError,
    AttendanceRecordNotFoundError,
    EmployeeNotActiveError,
    EmployeeOnLeaveError,
    InvalidWorkModeError,
    ShiftNotFoundError,
    ShiftScopeTakenError,
    ShiftTimeInvalidError,
)
from app.domains.attendance.repository import (
    AttendanceFilters,
    AttendanceRepository,
    EmployeeContext,
    ShiftRepository,
)
from app.domains.attendance.schemas import (
    AttendanceRecord,
    AttendanceRecordListPage,
    Board,
    BoardAction,
    BoardActivity,
    BoardCounts,
    BoardPresenceRow,
    CheckInRequest,
    CheckOutRequest,
    Shift,
    ShiftCreate,
    ShiftList,
    ShiftUpdate,
    WorkMode,
)
from app.domains.employees.exceptions import EmployeeNotFoundError
from app.domains.employees.schemas import EmployeeStatus
from app.domains.organizations.service import LocationService
from app.shared.audit import AuditEntryCreate, AuditWriter
from app.shared.identity import Identity, Role
from app.shared.outbox import EventOutbox
from app.shared.pagination import PageParams

ACTIVITY_LIMIT = 20


def _ref(value: UUID | None) -> str | None:
    return str(value) if value is not None else None


def _jsonable(value: Any) -> Any:
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, time):
        return value.strftime("%H:%M")
    return value


def _expected_shift(shifts: Sequence[Shift], location_id: UUID) -> Shift | None:
    default: Shift | None = None
    for shift in shifts:
        if shift.location_id is None:
            default = shift
        elif shift.location_id == location_id:
            return shift
    return default


def _shift_boundary(shift: Shift, workday: date, timezone: ZoneInfo) -> datetime:
    start = datetime.combine(workday, shift.start_time, tzinfo=timezone)
    return start + timedelta(minutes=shift.grace_minutes)


def _presence_status(
    record: AttendanceRecord,
) -> Literal["present", "remote", "checked_out"]:
    if record.checked_out_at is not None:
        return "checked_out"
    if record.work_mode == WorkMode.REMOTE:
        return "remote"
    return "present"


def _minutes_past_boundary(
    checked_in_at: datetime,
    workday: date,
    shift: Shift | None,
    timezone: ZoneInfo,
) -> int | None:
    if shift is None:
        return None
    boundary = _shift_boundary(shift, workday, timezone)
    return max(0, int((checked_in_at - boundary).total_seconds() // 60))


def _minutes_late(
    record: AttendanceRecord, shift: Shift | None, timezone: ZoneInfo
) -> int | None:
    if not record.late:
        return None
    return _minutes_past_boundary(record.checked_in_at, record.workday, shift, timezone)


def _presence_row(
    record: AttendanceRecord, shift: Shift | None, timezone: ZoneInfo
) -> BoardPresenceRow:
    return BoardPresenceRow(
        employee_id=record.employee_id,
        status=_presence_status(record),
        late=record.late,
        minutes_late=_minutes_late(record, shift, timezone),
        since=(
            record.checked_out_at
            if record.checked_out_at is not None
            else record.checked_in_at
        ),
        attendance_id=record.id,
    )


def _absent_rows(
    visible: Sequence[EmployeeContext],
    records: Sequence[AttendanceRecord],
    shifts: Sequence[Shift],
    board_date: date,
    now: datetime,
    covered: set[UUID],
) -> list[BoardPresenceRow]:
    recorded = {record.employee_id for record in records}
    rows: list[BoardPresenceRow] = []
    for context in visible:
        if (
            context.status != EmployeeStatus.ACTIVE
            or context.id in recorded
            or context.id in covered
        ):
            continue
        shift = _expected_shift(shifts, context.location_id)
        if shift is None:
            continue
        boundary = _shift_boundary(shift, board_date, ZoneInfo(context.timezone))
        if now > boundary:
            rows.append(
                BoardPresenceRow(
                    employee_id=context.id,
                    status="absent",
                    late=False,
                    minutes_late=None,
                    since=None,
                    attendance_id=None,
                )
            )
    return rows


@dataclass(frozen=True, slots=True)
class AttendanceMutation:
    record: AttendanceRecord
    events: tuple[dict[str, Any], ...]


@dataclass(frozen=True, slots=True)
class BoardDetail:
    date: date
    counts: BoardCounts
    rows: list[BoardPresenceRow]
    activity: list[BoardActivity]


class AttendanceService:
    def __init__(
        self,
        repo: AttendanceRepository,
        shifts: ShiftRepository,
        audit: AuditWriter,
        outbox: EventOutbox,
    ) -> None:
        self._repo = repo
        self._shifts = shifts
        self._audit = audit
        self._outbox = outbox

    async def check_in(
        self, identity: Identity, payload: CheckInRequest, now: datetime
    ) -> AttendanceMutation:
        tenant_id = identity.tenant_id
        if identity.employee_id is None:
            raise EmployeeNotFoundError()
        context = await self._repo.employee_context(tenant_id, identity.employee_id)
        if context is None:
            raise EmployeeNotFoundError()
        if context.status != EmployeeStatus.ACTIVE:
            raise EmployeeNotActiveError()
        location_timezone = ZoneInfo(context.timezone)
        workday = now.astimezone(location_timezone).date()
        if await self._repo.covers_leave(tenant_id, context.id, workday):
            raise EmployeeOnLeaveError()
        if await self._repo.open_for_employee(tenant_id, context.id) is not None:
            raise AttendanceAlreadyCheckedInError()
        try:
            work_mode = WorkMode(payload.work_mode)
        except ValueError:
            raise InvalidWorkModeError() from None

        shift = await self._resolve_shift(tenant_id, context.location_id)
        late = False
        if shift is not None:
            late = now > _shift_boundary(shift, workday, location_timezone)

        persisted_minutes_late = (
            _minutes_past_boundary(now, workday, shift, location_timezone)
            if late
            else None
        )

        record = await self._repo.add(
            tenant_id,
            uuid7(),
            employee_id=context.id,
            workday=workday,
            checked_in_at=now,
            work_mode=work_mode,
            late=late,
            shift_id=shift.id if shift is not None else None,
            check_in_note=payload.check_in_note,
            minutes_late=persisted_minutes_late,
        )

        minutes_late = persisted_minutes_late or 0

        produced: list[dict[str, Any]] = [
            attendance_checked_in(
                tenant_id=tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                attendance_id=record.id,
                employee_id=record.employee_id,
                workday=record.workday,
                work_mode=work_mode.value,
                late=late,
                minutes_late=minutes_late if late else None,
            )
        ]
        if late and shift is not None:
            produced.append(
                attendance_late(
                    tenant_id=tenant_id,
                    actor_id=identity.actor_id,
                    occurred_at=now,
                    attendance_id=record.id,
                    employee_id=record.employee_id,
                    workday=record.workday,
                    shift_id=shift.id,
                    minutes_late=minutes_late,
                )
            )

        for envelope in produced:
            await self._outbox.append(envelope)

        await self._audit.write(
            AuditEntryCreate(
                tenant_id=tenant_id,
                actor_id=identity.actor_id,
                action="attendance.checked_in",
                entity_type="attendance",
                entity_id=record.id,
                occurred_at=now,
                changes={
                    "employee_id": {"old": None, "new": str(record.employee_id)},
                    "workday": {"old": None, "new": record.workday.isoformat()},
                    "work_mode": {"old": None, "new": work_mode.value},
                    "late": {"old": None, "new": late},
                    "shift_id": {"old": None, "new": _ref(record.shift_id)},
                },
            )
        )
        return AttendanceMutation(record=record, events=tuple(produced))

    async def check_out(
        self,
        identity: Identity,
        record_id: UUID,
        payload: CheckOutRequest,
        now: datetime,
    ) -> AttendanceMutation:
        tenant_id = identity.tenant_id
        record = await self._repo.get(tenant_id, record_id)
        if (
            identity.employee_id is None
            or record is None
            or record.employee_id != identity.employee_id
        ):
            raise AttendanceRecordNotFoundError()
        if record.checked_out_at is not None:
            raise AttendanceNotOpenError()

        context = await self._repo.employee_context(tenant_id, identity.employee_id)
        if context is None:  # pragma: no cover — the record proves the employee
            raise EmployeeNotFoundError()
        if context.status != EmployeeStatus.ACTIVE:
            raise EmployeeNotActiveError()

        duration_minutes = max(
            0, int((now - record.checked_in_at).total_seconds() // 60)
        )
        closed = await self._repo.close(
            tenant_id,
            record_id,
            checked_out_at=now,
            duration_minutes=duration_minutes,
            check_out_note=payload.check_out_note,
        )
        if closed is None:
            raise AttendanceNotOpenError()

        shift = (
            await self._shifts.get(tenant_id, closed.shift_id)
            if closed.late and closed.shift_id is not None
            else None
        )
        minutes_late = _minutes_late(closed, shift, ZoneInfo(context.timezone))

        produced: list[dict[str, Any]] = [
            attendance_checked_out(
                tenant_id=tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                attendance_id=closed.id,
                employee_id=closed.employee_id,
                workday=closed.workday,
                duration_minutes=duration_minutes,
                late=closed.late,
                minutes_late=minutes_late,
            )
        ]
        for envelope in produced:
            await self._outbox.append(envelope)

        await self._audit.write(
            AuditEntryCreate(
                tenant_id=tenant_id,
                actor_id=identity.actor_id,
                action="attendance.checked_out",
                entity_type="attendance",
                entity_id=closed.id,
                occurred_at=now,
                changes={
                    "checked_out_at": {"old": None, "new": now.isoformat()},
                    "duration_minutes": {
                        "old": None,
                        "new": closed.duration_minutes,
                    },
                },
            )
        )
        return AttendanceMutation(record=closed, events=tuple(produced))

    async def list_records(
        self,
        identity: Identity,
        *,
        employee_id: UUID | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        late: bool | None = None,
        page: PageParams,
    ) -> AttendanceRecordListPage:
        effective = await self._visible_employee_ids(identity, employee_id)
        filters = AttendanceFilters(
            employee_ids=effective,
            from_date=from_date,
            to_date=to_date,
            late=late,
        )
        items, total = await self._repo.list(identity.tenant_id, filters, page)
        return AttendanceRecordListPage(items=list(items), page=page.make_page(total))

    async def board_detail(
        self, identity: Identity, board_date: date, now: datetime
    ) -> BoardDetail:
        tenant_id = identity.tenant_id
        visible = await self._scoped_employees(identity)
        employee_ids = (
            [context.id for context in visible]
            if identity.role == Role.MANAGER
            else None
        )
        records = await self._repo.for_workday(tenant_id, board_date, employee_ids)
        shifts = await self._shifts.list(tenant_id)
        shifts_by_id = {shift.id: shift for shift in shifts}
        timezones = {context.id: context.timezone for context in visible}
        coverage = await self._repo.leave_coverage(tenant_id, board_date)
        covered = {context.id for context in visible if context.id in coverage}

        rows: list[BoardPresenceRow] = []
        current: list[AttendanceRecord] = []
        seen: set[UUID] = set()
        for record in records:
            if record.employee_id in seen:
                continue
            seen.add(record.employee_id)
            if record.employee_id in covered:
                continue
            current.append(record)
            rows.append(
                _presence_row(
                    record,
                    shifts_by_id.get(record.shift_id)
                    if record.shift_id is not None
                    else None,
                    ZoneInfo(timezones.get(record.employee_id, "UTC")),
                )
            )
        for context in visible:
            if context.id not in covered:
                continue
            rows.append(
                BoardPresenceRow(
                    employee_id=context.id,
                    status="on_leave",
                    late=False,
                    minutes_late=None,
                    since=None,
                    attendance_id=None,
                )
            )
        absent_rows = _absent_rows(visible, records, shifts, board_date, now, covered)
        rows.extend(absent_rows)

        counts = BoardCounts(
            present=sum(
                1
                for record in current
                if record.checked_out_at is None and record.work_mode == WorkMode.ONSITE
            ),
            remote=sum(
                1
                for record in current
                if record.checked_out_at is None and record.work_mode == WorkMode.REMOTE
            ),
            late=sum(1 for record in current if record.late),
            on_leave=len(covered),
            absent=len(absent_rows),
            checked_out=sum(
                1 for record in current if record.checked_out_at is not None
            ),
        )

        activity: list[BoardActivity] = []
        for record in records:
            activity.append(
                BoardActivity(
                    occurred_at=record.checked_in_at,
                    employee_id=record.employee_id,
                    action=BoardAction.CHECKED_IN,
                )
            )
            if record.checked_out_at is not None:
                activity.append(
                    BoardActivity(
                        occurred_at=record.checked_out_at,
                        employee_id=record.employee_id,
                        action=BoardAction.CHECKED_OUT,
                    )
                )
        activity.sort(key=lambda entry: entry.occurred_at, reverse=True)
        return BoardDetail(
            date=board_date,
            counts=counts,
            rows=rows,
            activity=activity[:ACTIVITY_LIMIT],
        )

    async def board(self, identity: Identity, board_date: date, now: datetime) -> Board:
        detail = await self.board_detail(identity, board_date, now)
        return Board(date=detail.date, counts=detail.counts, activity=detail.activity)

    async def visible_employee_scope(
        self, identity: Identity
    ) -> frozenset[UUID] | None:
        if identity.role != Role.MANAGER:
            return None
        return frozenset(
            context.id for context in await self._scoped_employees(identity)
        )

    async def _visible_employee_ids(
        self, identity: Identity, employee_id: UUID | None
    ) -> Sequence[UUID] | None:
        if identity.role in (Role.EMPLOYEE, Role.FINANCE):
            if identity.employee_id is None:
                if employee_id is not None:
                    raise EmployeeNotFoundError()
                return []
            if employee_id is not None and employee_id != identity.employee_id:
                raise EmployeeNotFoundError()
            return [identity.employee_id]
        if identity.role == Role.MANAGER:
            visible = await self._scoped_employees(identity)
            visible_ids = [context.id for context in visible]
            if employee_id is not None:
                if employee_id not in visible_ids:
                    raise EmployeeNotFoundError()
                return [employee_id]
            return visible_ids
        return [employee_id] if employee_id is not None else None

    async def _scoped_employees(self, identity: Identity) -> Sequence[EmployeeContext]:
        if identity.role == Role.MANAGER:
            if identity.employee_id is None:
                return []
            return await self._repo.visible_employees(
                identity.tenant_id, manager_id=identity.employee_id
            )
        return await self._repo.visible_employees(identity.tenant_id)

    async def _resolve_shift(self, tenant_id: UUID, location_id: UUID) -> Shift | None:
        return _expected_shift(await self._shifts.list(tenant_id), location_id)


class ShiftService:
    def __init__(
        self,
        repo: ShiftRepository,
        locations: LocationService,
        audit: AuditWriter,
    ) -> None:
        self._repo = repo
        self._locations = locations
        self._audit = audit

    async def list(self, identity: Identity) -> ShiftList:
        return list(await self._repo.list(identity.tenant_id))

    async def create(
        self, identity: Identity, payload: ShiftCreate, now: datetime
    ) -> Shift:
        tenant_id = identity.tenant_id
        if payload.end_time <= payload.start_time:
            raise ShiftTimeInvalidError()
        if payload.location_id is not None:
            await self._locations.get(identity, payload.location_id)
        if await self._repo.scope_taken(tenant_id, payload.location_id):
            raise ShiftScopeTakenError()

        shift = await self._repo.add(
            tenant_id,
            uuid7(),
            name=payload.name,
            start_time=payload.start_time,
            end_time=payload.end_time,
            grace_minutes=payload.grace_minutes,
            location_id=payload.location_id,
        )
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=tenant_id,
                actor_id=identity.actor_id,
                action="shift.created",
                entity_type="shift",
                entity_id=shift.id,
                occurred_at=now,
                changes={
                    "name": {"old": None, "new": shift.name},
                    "start_time": {"old": None, "new": _jsonable(shift.start_time)},
                    "end_time": {"old": None, "new": _jsonable(shift.end_time)},
                    "grace_minutes": {"old": None, "new": shift.grace_minutes},
                    "location_id": {"old": None, "new": _ref(shift.location_id)},
                },
            )
        )
        return shift

    async def update(
        self,
        identity: Identity,
        shift_id: UUID,
        payload: ShiftUpdate,
        now: datetime,
    ) -> Shift:
        tenant_id = identity.tenant_id
        existing = await self._repo.get(tenant_id, shift_id)
        if existing is None:
            raise ShiftNotFoundError()
        changes = {
            field: value
            for field, value in payload.model_dump(exclude_unset=True).items()
            if getattr(existing, field) != value
        }
        if not changes:
            return existing

        start = changes.get("start_time", existing.start_time)
        end = changes.get("end_time", existing.end_time)
        if end <= start:
            raise ShiftTimeInvalidError()
        if "location_id" in changes and changes["location_id"] != existing.location_id:
            new_location_id: UUID | None = changes["location_id"]
            if new_location_id is not None:
                await self._locations.get(identity, new_location_id)
            if await self._repo.scope_taken(
                tenant_id, new_location_id, exclude_id=shift_id
            ):
                raise ShiftScopeTakenError()

        updated = await self._repo.update(tenant_id, shift_id, **changes)
        if updated is None:  # pragma: no cover — lost race between get and update
            raise ShiftNotFoundError()
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=tenant_id,
                actor_id=identity.actor_id,
                action="shift.updated",
                entity_type="shift",
                entity_id=shift_id,
                occurred_at=now,
                changes={
                    field: {
                        "old": _jsonable(getattr(existing, field)),
                        "new": _jsonable(getattr(updated, field)),
                    }
                    for field in changes
                },
            )
        )
        return updated
