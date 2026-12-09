from app.shared.errors import ForbiddenError
from app.shared.identity import Identity, Role

MANAGE_ROLES = frozenset({Role.HR, Role.ADMIN, Role.SUPER_ADMIN})
READ_ROLES = frozenset({Role.HR, Role.ADMIN, Role.SUPER_ADMIN, Role.MANAGER})


def ensure_can_manage_employees(identity: Identity) -> None:
    if identity.role not in MANAGE_ROLES:
        raise ForbiddenError("Not allowed to manage employees")


def ensure_can_read_employees(identity: Identity) -> None:
    if identity.role not in READ_ROLES:
        raise ForbiddenError("Not allowed to read employees")


def ensure_can_read_self(identity: Identity) -> None:
    pass
