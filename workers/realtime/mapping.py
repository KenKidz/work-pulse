from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from pydantic import ValidationError

from app.shared.presence import PresenceFact, PresenceReason, PresenceStatus

CHECKED_IN = "attendance.checked_in"
CHECKED_OUT = "attendance.checked_out"
LEAVE_APPROVED = "leave.approved"

_REALTIME_EVENT_TYPES = frozenset({CHECKED_IN, CHECKED_OUT, LEAVE_APPROVED})

_CHECKED_IN_STATUS: dict[str, PresenceStatus] = {
    "onsite": "present",
    "remote": "remote",
}


def _today() -> date:
    return datetime.now(UTC).date()


def is_realtime_envelope(
    envelope: Mapping[str, Any], *, today: date | None = None
) -> bool:
    event_type = envelope.get("event_type")
    version = envelope.get("version")
    if (
        not isinstance(event_type, str)
        or event_type not in _REALTIME_EVENT_TYPES
        or isinstance(version, bool)
        or version != 1
    ):
        return False
    if event_type != LEAVE_APPROVED:
        return True
    window = _leave_window(envelope)
    if window is None:
        return False
    start_date, end_date = window
    return start_date <= (today or _today()) <= end_date


def map_envelope(
    envelope: Mapping[str, Any], *, today: date | None = None
) -> PresenceFact | None:
    consume_date = today if today is not None else _today()
    if not is_realtime_envelope(envelope, today=consume_date):
        return None
    try:
        return _build_fact(envelope, today=consume_date)
    except (KeyError, TypeError, ValueError, ValidationError):
        return None


def _leave_window(envelope: Mapping[str, Any]) -> tuple[date, date] | None:
    try:
        data = envelope["data"]
        if not isinstance(data, Mapping):
            return None
        return _workday(data["start_date"]), _workday(data["end_date"])
    except (KeyError, TypeError, ValueError):
        return None


def _build_fact(envelope: Mapping[str, Any], *, today: date) -> PresenceFact:
    data = envelope["data"]
    if not isinstance(data, Mapping):
        raise TypeError("data must be an object")
    event_type = envelope["event_type"]
    occurred_at = _timestamp(envelope["occurred_at"])

    if event_type == LEAVE_APPROVED:
        window = _leave_window(envelope)
        if window is None or not (window[0] <= today <= window[1]):
            raise ValueError("leave does not cover the consume date")
        return PresenceFact(
            tenant_id=_identifier(envelope["tenant_id"]),
            workday=today,
            employee_id=_identifier(data["employee_id"]),
            attendance_id=None,
            status="on_leave",
            late=False,
            minutes_late=None,
            since=None,
            reason="leave_approved",
            occurred_at=occurred_at,
        )

    status: PresenceStatus
    reason: PresenceReason
    if event_type == CHECKED_IN:
        mode = data["work_mode"]
        mode_status = _CHECKED_IN_STATUS.get(mode) if isinstance(mode, str) else None
        if mode_status is None:
            raise ValueError("unknown work_mode")
        status = mode_status
        reason = "checked_in"
    else:
        status = "checked_out"
        reason = "checked_out"

    return PresenceFact(
        tenant_id=_identifier(envelope["tenant_id"]),
        workday=_workday(data["workday"]),
        employee_id=_identifier(data["employee_id"]),
        attendance_id=_identifier(data["attendance_id"]),
        status=status,
        late=_flag(data, "late"),
        minutes_late=_minutes_late(data),
        since=occurred_at,
        reason=reason,
        occurred_at=occurred_at,
    )


def _identifier(value: Any) -> UUID:
    return UUID(str(value))


def _timestamp(value: Any) -> datetime:
    if not isinstance(value, str):
        raise TypeError("occurred_at must be a string")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("occurred_at must be timezone-aware")
    return parsed


def _workday(value: Any) -> date:
    if not isinstance(value, str):
        raise TypeError("workday must be a string")
    return date.fromisoformat(value)


def _flag(data: Mapping[str, Any], key: str) -> bool:
    value = data.get(key, False)
    if not isinstance(value, bool):
        raise TypeError(f"{key} must be a boolean")
    return value


def _minutes_late(data: Mapping[str, Any]) -> int | None:
    value = data.get("minutes_late")
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("minutes_late must be a non-negative integer or null")
    return value
