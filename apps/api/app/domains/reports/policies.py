from app.shared.errors import ForbiddenError
from app.shared.identity import Identity, Role

REPORT_READ_ROLES = frozenset(
    {
        Role.MANAGER,
        Role.HR,
        Role.FINANCE,
        Role.ADMIN,
        Role.SUPER_ADMIN,
    }
)


def ensure_can_read_reports(identity: Identity) -> None:
    if identity.role not in REPORT_READ_ROLES:
        raise ForbiddenError("Not allowed to view reports")


__all__ = ["REPORT_READ_ROLES", "ensure_can_read_reports"]
