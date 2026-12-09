from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from uuid_utils.compat import uuid7

EventName = Literal[
    "performance.goal_created",
    "performance.goal_activated",
    "performance.goal_completed",
    "performance.goal_cancelled",
    "performance.review_started",
    "performance.review_completed",
    "performance.review_cancelled",
    "performance.feedback_submitted",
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


def goal_created(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    goal_id: UUID,
    employee_id: UUID,
) -> dict[str, Any]:
    return _envelope(
        "performance.goal_created",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "goal_id": str(goal_id),
            "employee_id": str(employee_id),
            "status": "draft",
        },
    )


def goal_activated(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    goal_id: UUID,
    employee_id: UUID,
) -> dict[str, Any]:
    return _envelope(
        "performance.goal_activated",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "goal_id": str(goal_id),
            "employee_id": str(employee_id),
            "status": "active",
        },
    )


def goal_completed(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    goal_id: UUID,
    employee_id: UUID,
) -> dict[str, Any]:
    return _envelope(
        "performance.goal_completed",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "goal_id": str(goal_id),
            "employee_id": str(employee_id),
            "status": "completed",
        },
    )


def goal_cancelled(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    goal_id: UUID,
    employee_id: UUID,
) -> dict[str, Any]:
    return _envelope(
        "performance.goal_cancelled",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "goal_id": str(goal_id),
            "employee_id": str(employee_id),
            "status": "cancelled",
        },
    )


def review_started(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    review_id: UUID,
    employee_id: UUID,
) -> dict[str, Any]:
    return _envelope(
        "performance.review_started",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "review_id": str(review_id),
            "employee_id": str(employee_id),
            "status": "draft",
        },
    )


def review_completed(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    review_id: UUID,
    employee_id: UUID,
) -> dict[str, Any]:
    return _envelope(
        "performance.review_completed",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "review_id": str(review_id),
            "employee_id": str(employee_id),
            "status": "completed",
        },
    )


def review_cancelled(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    review_id: UUID,
    employee_id: UUID,
) -> dict[str, Any]:
    return _envelope(
        "performance.review_cancelled",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "review_id": str(review_id),
            "employee_id": str(employee_id),
            "status": "cancelled",
        },
    )


def feedback_submitted(
    *,
    tenant_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    feedback_id: UUID,
    review_id: UUID,
    employee_id: UUID,
) -> dict[str, Any]:
    return _envelope(
        "performance.feedback_submitted",
        tenant_id,
        actor_id,
        occurred_at,
        {
            "feedback_id": str(feedback_id),
            "review_id": str(review_id),
            "employee_id": str(employee_id),
        },
    )
