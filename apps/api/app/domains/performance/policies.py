from uuid import UUID

from app.domains.performance.exceptions import (
    FeedbackAccessDeniedError,
    PerformanceDeniedError,
)
from app.shared.identity import Identity, Role

MANAGEMENT_ROLES = frozenset({Role.HR, Role.ADMIN, Role.SUPER_ADMIN})
GOAL_ROLES = MANAGEMENT_ROLES | {Role.EMPLOYEE, Role.MANAGER}
REVIEW_ROLES = MANAGEMENT_ROLES | {Role.MANAGER}
RECORD_SKILL_ROLES = GOAL_ROLES
CATALOG_ROLES = MANAGEMENT_ROLES


def is_management(identity: Identity) -> bool:
    return identity.role in MANAGEMENT_ROLES


def ensure_can_manage_goals(identity: Identity) -> None:
    if identity.role not in GOAL_ROLES:
        raise PerformanceDeniedError()


def ensure_can_run_reviews(
    identity: Identity, subject_employee_id: UUID | None = None
) -> None:
    if identity.role not in REVIEW_ROLES:
        raise PerformanceDeniedError()
    if subject_employee_id is not None and identity.employee_id == subject_employee_id:
        raise PerformanceDeniedError()


def ensure_can_nominate(identity: Identity, *, is_author: bool) -> None:
    if identity.role in MANAGEMENT_ROLES:
        return
    if identity.role is Role.MANAGER and is_author:
        return
    raise PerformanceDeniedError()


def ensure_can_manage_skills(identity: Identity) -> None:
    if identity.role not in CATALOG_ROLES:
        raise PerformanceDeniedError()


def ensure_can_record_skills(identity: Identity) -> None:
    if identity.role not in RECORD_SKILL_ROLES:
        raise PerformanceDeniedError()


def ensure_can_view_feedback(
    identity: Identity,
    *,
    is_author: bool,
    is_provider: bool,
    is_subject: bool,
) -> None:
    if is_subject:
        raise FeedbackAccessDeniedError()
    if is_author or is_provider or identity.role in MANAGEMENT_ROLES:
        return
    raise PerformanceDeniedError()
