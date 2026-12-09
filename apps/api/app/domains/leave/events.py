from datetime import UTC, date, datetime
from typing import Any, Literal
from uuid import UUID

from uuid_utils.compat import uuid7

EventName = Literal[
    "leave.requested",
    "leave.approved",
    "leave.rejected",
    "leave.withdrawn",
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


def leave_requested(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    leave_request_id: UUID,
    employee_id: UUID,
    leave_type_code: str,
    start_date: date,
    end_date: date,
    days: int,
) -> dict[str, Any]:
    return _envelope(
        "leave.requested",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "leave_request_id": str(leave_request_id),
            "employee_id": str(employee_id),
            "leave_type_code": leave_type_code,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "days": days,
        },
    )


def leave_approved(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    leave_request_id: UUID,
    employee_id: UUID,
    leave_type_code: str,
    start_date: date,
    end_date: date,
    days: int,
    decided_by: UUID,
) -> dict[str, Any]:
    return _envelope(
        "leave.approved",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "leave_request_id": str(leave_request_id),
            "employee_id": str(employee_id),
            "leave_type_code": leave_type_code,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "days": days,
            "decided_by": str(decided_by),
        },
    )


def leave_rejected(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    leave_request_id: UUID,
    employee_id: UUID,
    leave_type_code: str,
    start_date: date,
    end_date: date,
    decided_by: UUID,
) -> dict[str, Any]:
    return _envelope(
        "leave.rejected",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "leave_request_id": str(leave_request_id),
            "employee_id": str(employee_id),
            "leave_type_code": leave_type_code,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "decided_by": str(decided_by),
        },
    )


def leave_withdrawn(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    leave_request_id: UUID,
    employee_id: UUID,
    start_date: date,
    end_date: date,
) -> dict[str, Any]:
    return _envelope(
        "leave.withdrawn",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "leave_request_id": str(leave_request_id),
            "employee_id": str(employee_id),
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
        },
    )
