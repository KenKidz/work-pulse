from app.shared.errors import ForbiddenError
from app.shared.identity import Identity, Role

BOARD_ROLES = frozenset({Role.MANAGER, Role.HR, Role.ADMIN, Role.SUPER_ADMIN})
SHIFT_ROLES = frozenset({Role.HR, Role.ADMIN, Role.SUPER_ADMIN})


def ensure_can_read_records(identity: Identity) -> None:
    pass


def ensure_can_read_board(identity: Identity) -> None:
    if identity.role not in BOARD_ROLES:
        raise ForbiddenError("Not allowed to read the attendance board")


def ensure_can_manage_shifts(identity: Identity) -> None:
    if identity.role not in SHIFT_ROLES:
        raise ForbiddenError("Not allowed to manage shifts")
