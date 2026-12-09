from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from uuid_utils.compat import uuid7

EventName = Literal[
    "overtime.requested",
    "overtime.approved",
    "overtime.verified",
    "overtime.rejected",
    "overtime.withdrawn",
]
RejectedFrom = Literal["requested", "manager_approved", "hr_verified"]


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


def _hours(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01")))


def overtime_requested(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    overtime_id: UUID,
    employee_id: UUID,
    work_date: date,
    hours: Decimal,
) -> dict[str, Any]:
    return _envelope(
        "overtime.requested",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "overtime_id": str(overtime_id),
            "employee_id": str(employee_id),
            "work_date": work_date.isoformat(),
            "hours": _hours(hours),
        },
    )


def overtime_approved(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    overtime_id: UUID,
    employee_id: UUID,
    work_date: date,
    hours: Decimal,
    approved_by: UUID,
) -> dict[str, Any]:
    return _envelope(
        "overtime.approved",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "overtime_id": str(overtime_id),
            "employee_id": str(employee_id),
            "work_date": work_date.isoformat(),
            "hours": _hours(hours),
            "approved_by": str(approved_by),
        },
    )


def overtime_verified(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    overtime_id: UUID,
    employee_id: UUID,
    work_date: date,
    hours: Decimal,
    verified_by: UUID,
) -> dict[str, Any]:
    return _envelope(
        "overtime.verified",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "overtime_id": str(overtime_id),
            "employee_id": str(employee_id),
            "work_date": work_date.isoformat(),
            "hours": _hours(hours),
            "verified_by": str(verified_by),
        },
    )


def overtime_rejected(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    overtime_id: UUID,
    employee_id: UUID,
    work_date: date,
    hours: Decimal,
    rejected_by: UUID,
    rejected_from: RejectedFrom,
) -> dict[str, Any]:
    return _envelope(
        "overtime.rejected",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "overtime_id": str(overtime_id),
            "employee_id": str(employee_id),
            "work_date": work_date.isoformat(),
            "hours": _hours(hours),
            "rejected_by": str(rejected_by),
            "rejected_from": rejected_from,
        },
    )


def overtime_withdrawn(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    overtime_id: UUID,
    employee_id: UUID,
    work_date: date,
) -> dict[str, Any]:
    return _envelope(
        "overtime.withdrawn",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "overtime_id": str(overtime_id),
            "employee_id": str(employee_id),
            "work_date": work_date.isoformat(),
        },
    )
