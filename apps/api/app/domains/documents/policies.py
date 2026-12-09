from collections.abc import Collection
from uuid import UUID

from app.shared.errors import ForbiddenError
from app.shared.identity import Identity, Role

MANAGEMENT_ROLES = frozenset({Role.HR, Role.ADMIN, Role.SUPER_ADMIN})


def ensure_can_manage(identity: Identity) -> None:
    if identity.role not in MANAGEMENT_ROLES:
        raise ForbiddenError()


def ensure_can_read(
    identity: Identity,
    target_employee_id: UUID,
    visible_employee_ids: Collection[UUID],
) -> None:
    if identity.employee_id is not None and identity.employee_id == target_employee_id:
        return
    if identity.role in MANAGEMENT_ROLES:
        return
    if identity.role is Role.MANAGER and target_employee_id in visible_employee_ids:
        return
    raise ForbiddenError()
