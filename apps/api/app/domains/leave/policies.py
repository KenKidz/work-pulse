from app.shared.errors import ForbiddenError
from app.shared.identity import Identity, Role

DECIDER_ROLES = frozenset({Role.MANAGER, Role.HR, Role.ADMIN, Role.SUPER_ADMIN})


def ensure_can_decide(identity: Identity) -> None:
    if identity.role not in DECIDER_ROLES:
        raise ForbiddenError("Not allowed to decide leave requests")
