from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from uuid_utils.compat import uuid7

EventName = Literal["payroll.calculated", "payslip.issued"]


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


def payroll_calculated(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    run_id: UUID,
    period: str,
    employee_count: int,
) -> dict[str, Any]:
    return _envelope(
        "payroll.calculated",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "run_id": str(run_id),
            "period": period,
            "employee_count": employee_count,
        },
    )


def payslip_issued(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    payslip_id: UUID,
    run_id: UUID,
    employee_id: UUID,
    period: str,
) -> dict[str, Any]:
    return _envelope(
        "payslip.issued",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "payslip_id": str(payslip_id),
            "run_id": str(run_id),
            "employee_id": str(employee_id),
            "period": period,
        },
    )
