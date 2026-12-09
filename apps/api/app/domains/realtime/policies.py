from app.shared.errors import ForbiddenError
from app.shared.identity import Identity, Role

BOARD_ROLES = frozenset({Role.MANAGER, Role.HR, Role.ADMIN, Role.SUPER_ADMIN})


def ensure_can_read_presence(identity: Identity) -> None:
    if identity.role not in BOARD_ROLES:
        raise ForbiddenError("Not allowed to read the realtime board")
