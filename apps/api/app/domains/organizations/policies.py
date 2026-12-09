from app.shared.errors import ForbiddenError
from app.shared.identity import Identity, Role

MANAGE_ROLES = frozenset({Role.HR, Role.ADMIN, Role.SUPER_ADMIN})


def ensure_can_read(identity: Identity) -> None:
    pass


def ensure_can_manage(identity: Identity) -> None:
    if identity.role not in MANAGE_ROLES:
        raise ForbiddenError("Not allowed to manage organization data")
