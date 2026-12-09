from app.shared.errors import ForbiddenError
from app.shared.identity import Identity, Role

MANAGER_STEP_ROLES = frozenset({Role.MANAGER, Role.HR, Role.ADMIN, Role.SUPER_ADMIN})
HR_STEP_ROLES = frozenset({Role.HR, Role.ADMIN, Role.SUPER_ADMIN})


def ensure_can_approve(identity: Identity) -> None:
    if identity.role not in MANAGER_STEP_ROLES:
        raise ForbiddenError("Not allowed to approve overtime requests")


def ensure_can_verify(identity: Identity) -> None:
    if identity.role not in HR_STEP_ROLES:
        raise ForbiddenError("Not allowed to verify overtime requests")
