from collections.abc import Mapping
from datetime import date
from typing import Any
from uuid import UUID

from app.domains.notifications.models import NotificationKind
from app.domains.notifications.schemas import (
    NotificationContent,
    NotificationIntent,
    SubjectFacts,
)

LEAVE_REQUESTED = "leave.requested"
LEAVE_APPROVED = "leave.approved"
LEAVE_REJECTED = "leave.rejected"
LEAVE_WITHDRAWN = "leave.withdrawn"
ATTENDANCE_LATE = "attendance.late"

TRIGGER_EVENT_TYPES = frozenset(
    {
        LEAVE_REQUESTED,
        LEAVE_APPROVED,
        LEAVE_REJECTED,
        LEAVE_WITHDRAWN,
        ATTENDANCE_LATE,
    }
)

_KINDS: dict[str, NotificationKind] = {
    LEAVE_REQUESTED: NotificationKind.LEAVE_REQUESTED,
    LEAVE_APPROVED: NotificationKind.LEAVE_APPROVED,
    LEAVE_REJECTED: NotificationKind.LEAVE_REJECTED,
    LEAVE_WITHDRAWN: NotificationKind.LEAVE_WITHDRAWN,
    ATTENDANCE_LATE: NotificationKind.ATTENDANCE_LATE,
}

MANAGER_ADDRESSED_KINDS = frozenset(
    {NotificationKind.LEAVE_REQUESTED, NotificationKind.ATTENDANCE_LATE}
)

KNOWN_EVENT_TYPES = frozenset(
    {
        "attendance.checked_in",
        "attendance.checked_out",
        ATTENDANCE_LATE,
        "document.deleted",
        "document.uploaded",
        "employee.created",
        "employee.terminated",
        "employee.transferred",
        "employee.updated",
        "interview.cancelled",
        "interview.completed",
        "interview.scheduled",
        "job.closed",
        "job.opened",
        "candidate.advanced",
        "candidate.created",
        "candidate.hired",
        "candidate.rejected",
        "candidate.withdrawn",
        LEAVE_APPROVED,
        LEAVE_REJECTED,
        LEAVE_REQUESTED,
        LEAVE_WITHDRAWN,
        "overtime.approved",
        "overtime.rejected",
        "overtime.requested",
        "overtime.verified",
        "overtime.withdrawn",
        "payroll.calculated",
        "payslip.issued",
        "performance.feedback_submitted",
        "performance.goal_activated",
        "performance.goal_cancelled",
        "performance.goal_completed",
        "performance.goal_created",
        "performance.review_cancelled",
        "performance.review_completed",
        "performance.review_started",
    }
)

_LEAVE_TYPE_CODES = frozenset({"annual", "sick", "unpaid"})


def is_trigger_envelope(envelope: Mapping[str, Any]) -> bool:
    event_type = envelope.get("event_type")
    version = envelope.get("version")
    return (
        isinstance(event_type, str)
        and event_type in TRIGGER_EVENT_TYPES
        and not isinstance(version, bool)
        and version == 1
    )


def is_known_event_type(event_type: Any) -> bool:
    return isinstance(event_type, str) and event_type in KNOWN_EVENT_TYPES


def map_envelope(envelope: Mapping[str, Any]) -> NotificationIntent | None:
    if not is_trigger_envelope(envelope):
        return None
    try:
        return _build_intent(envelope)
    except (KeyError, TypeError, ValueError):
        return None


def resolve_recipient(intent: NotificationIntent, facts: SubjectFacts) -> UUID | None:
    if intent.kind in MANAGER_ADDRESSED_KINDS:
        return facts.manager_id
    return intent.content.subject_employee_id


def _build_intent(envelope: Mapping[str, Any]) -> NotificationIntent:
    event_type = envelope["event_type"]
    if not isinstance(event_type, str):
        raise TypeError("event_type must be a string")
    data = envelope["data"]
    if not isinstance(data, Mapping):
        raise TypeError("data must be an object")

    employee_id = _identifier(data["employee_id"])
    kind = _KINDS.get(event_type)
    if kind is None:  # pragma: no cover — guarded by `is_trigger_envelope`
        raise ValueError("unsupported event type")

    return NotificationIntent(
        kind=kind,
        tenant_id=_identifier(envelope["tenant_id"]),
        event_id=_text(envelope["event_id"], "event_id"),
        event_type=event_type,
        recipient_employee_id=employee_id,
        content=_content(event_type, data, employee_id),
    )


def _content(
    event_type: str, data: Mapping[str, Any], employee_id: UUID
) -> NotificationContent:
    if event_type == LEAVE_REQUESTED:
        return NotificationContent(
            subject_employee_id=employee_id,
            leave_type_code=_leave_type(data["leave_type_code"]),
            start_date=_date(data["start_date"]),
            end_date=_date(data["end_date"]),
            days=_positive_int(data["days"], "days"),
        )
    if event_type == LEAVE_APPROVED:
        return NotificationContent(
            subject_employee_id=employee_id,
            leave_type_code=_leave_type(data["leave_type_code"]),
            start_date=_date(data["start_date"]),
            end_date=_date(data["end_date"]),
            days=_positive_int(data["days"], "days"),
            decided_by=_identifier(data["decided_by"]),
        )
    if event_type == LEAVE_REJECTED:
        return NotificationContent(
            subject_employee_id=employee_id,
            leave_type_code=_leave_type(data["leave_type_code"]),
            start_date=_date(data["start_date"]),
            end_date=_date(data["end_date"]),
            decided_by=_identifier(data["decided_by"]),
        )
    if event_type == LEAVE_WITHDRAWN:
        return NotificationContent(
            subject_employee_id=employee_id,
            start_date=_date(data["start_date"]),
            end_date=_date(data["end_date"]),
        )
    if event_type == ATTENDANCE_LATE:
        return NotificationContent(
            subject_employee_id=employee_id,
            workday=_date(data["workday"]),
            minutes_late=_non_negative_int(data["minutes_late"], "minutes_late"),
        )
    raise ValueError("unsupported event type")  # pragma: no cover


def _identifier(value: Any) -> UUID:
    if not isinstance(value, str):
        raise TypeError("identifier must be a string")
    return UUID(value)


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value:
        raise TypeError(f"{field} must be a non-empty string")
    return value


def _date(value: Any) -> date:
    if not isinstance(value, str):
        raise TypeError("date must be a string")
    return date.fromisoformat(value)


def _leave_type(value: Any) -> str:
    if not isinstance(value, str) or value not in _LEAVE_TYPE_CODES:
        raise ValueError("unknown leave type code")
    return value


def _positive_int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{field} must be a positive integer")
    return value


def _non_negative_int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field} must be a non-negative integer")
    return value
