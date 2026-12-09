from app.shared.errors import ForbiddenError
from app.shared.identity import Identity, Role

ADMIN_ROLES = frozenset({Role.ADMIN, Role.SUPER_ADMIN})


def ensure_can_manage_users(identity: Identity) -> None:
    if identity.role not in ADMIN_ROLES:
        raise ForbiddenError("Not allowed to manage users")
