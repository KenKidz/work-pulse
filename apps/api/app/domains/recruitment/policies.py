from app.domains.recruitment.exceptions import RecruitmentDeniedError
from app.shared.identity import Identity, Role

MANAGEMENT_ROLES = frozenset({Role.HR, Role.ADMIN, Role.SUPER_ADMIN})
READ_ROLES = MANAGEMENT_ROLES | {Role.MANAGER}


def is_management(identity: Identity) -> bool:
    return identity.role in MANAGEMENT_ROLES


def ensure_can_manage(identity: Identity) -> None:
    if not is_management(identity):
        raise RecruitmentDeniedError()


def ensure_has_standing(identity: Identity) -> None:
    if identity.role not in READ_ROLES:
        raise RecruitmentDeniedError()
