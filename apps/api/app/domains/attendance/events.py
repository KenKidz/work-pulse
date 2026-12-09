from datetime import UTC, date, datetime
from typing import Any, Literal
from uuid import UUID

from uuid_utils.compat import uuid7

EventName = Literal[
    "attendance.checked_in",
    "attendance.checked_out",
    "attendance.late",
]


def _envelope(
    event_type: EventName,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    data: dict[str, Any],
) -> dict[str, Any]:
    return {
        "event_id": f"evt_{uuid7()}",
        "event_type": event_type,
        "version": 1,
        "tenant_id": str(tenant_id),
        "occurred_at": occurred_at.astimezone(UTC).isoformat(),
        "actor_id": str(actor_id),
        "data": data,
    }


def attendance_checked_in(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    attendance_id: UUID,
    employee_id: UUID,
    workday: date,
    work_mode: str,
    late: bool,
    minutes_late: int | None,
) -> dict[str, Any]:
    return _envelope(
        "attendance.checked_in",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "attendance_id": str(attendance_id),
            "employee_id": str(employee_id),
            "workday": workday.isoformat(),
            "work_mode": work_mode,
            "late": late,
            "minutes_late": minutes_late,
        },
    )


def attendance_checked_out(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    attendance_id: UUID,
    employee_id: UUID,
    workday: date,
    duration_minutes: int,
    late: bool,
    minutes_late: int | None,
) -> dict[str, Any]:
    return _envelope(
        "attendance.checked_out",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "attendance_id": str(attendance_id),
            "employee_id": str(employee_id),
            "workday": workday.isoformat(),
            "duration_minutes": duration_minutes,
            "late": late,
            "minutes_late": minutes_late,
        },
    )


def attendance_late(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    attendance_id: UUID,
    employee_id: UUID,
    workday: date,
    shift_id: UUID,
    minutes_late: int,
) -> dict[str, Any]:
    return _envelope(
        "attendance.late",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "attendance_id": str(attendance_id),
            "employee_id": str(employee_id),
            "workday": workday.isoformat(),
            "shift_id": str(shift_id),
            "minutes_late": minutes_late,
        },
    )
