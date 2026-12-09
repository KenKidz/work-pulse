from collections.abc import Sequence
from uuid import UUID

import pytest

from app.domains.documents.policies import ensure_can_manage, ensure_can_read
from app.shared.errors import ForbiddenError
from app.shared.identity import Identity, Role

TENANT = UUID("00000000-0000-4000-8000-00000000000a")
USER = UUID("00000000-0000-4000-8000-000000000031")
SELF = UUID("00000000-0000-4000-8000-000000000002")
REPORT = UUID("00000000-0000-4000-8000-000000000003")
OTHER = UUID("00000000-0000-4000-8000-000000000004")

ALL_ROLES = (
    Role.EMPLOYEE,
    Role.MANAGER,
    Role.HR,
    Role.FINANCE,
    Role.ADMIN,
    Role.SUPER_ADMIN,
)
MANAGEMENT_ROLES = (Role.HR, Role.ADMIN, Role.SUPER_ADMIN)
MANAGER_TEAM = (SELF, REPORT)


def identity(
    role: Role = Role.HR,
    *,
    employee_id: UUID | None = SELF,
    tenant_id: UUID = TENANT,
) -> Identity:
    return Identity(
        tenant_id=tenant_id,
        actor_id=USER,
        role=role,
        employee_id=employee_id,
    )


def _assert_denied(exc: pytest.ExceptionInfo[ForbiddenError]) -> None:
    assert exc.value.status_code == 403
    assert exc.value.code == "forbidden"


def _visible(manager: Identity) -> Sequence[UUID]:
    return MANAGER_TEAM if manager.role is Role.MANAGER else ()


@pytest.mark.parametrize("role", MANAGEMENT_ROLES)
def test_management_roles_may_manage(role: Role) -> None:
    ensure_can_manage(identity(role))


@pytest.mark.parametrize("role", [Role.EMPLOYEE, Role.MANAGER, Role.FINANCE])
def test_non_management_roles_may_not_manage(role: Role) -> None:
    with pytest.raises(ForbiddenError) as exc:
        ensure_can_manage(identity(role))
    _assert_denied(exc)


@pytest.mark.parametrize("role", ALL_ROLES)
def test_owner_may_read_own_documents_regardless_of_role(role: Role) -> None:
    ensure_can_read(identity(role), SELF, _visible(identity(role)))


def test_unlinked_employee_may_not_read_anyone() -> None:
    with pytest.raises(ForbiddenError) as exc:
        ensure_can_read(identity(Role.EMPLOYEE, employee_id=None), SELF, ())
    _assert_denied(exc)


@pytest.mark.parametrize("target", [REPORT, OTHER])
def test_employee_may_not_read_another_employee(target: UUID) -> None:
    with pytest.raises(ForbiddenError) as exc:
        ensure_can_read(identity(Role.EMPLOYEE), target, ())
    _assert_denied(exc)


def test_scope_does_not_grant_an_employee_role() -> None:
    with pytest.raises(ForbiddenError) as exc:
        ensure_can_read(identity(Role.EMPLOYEE), REPORT, MANAGER_TEAM)
    _assert_denied(exc)


def test_manager_may_read_self_and_direct_reports() -> None:
    manager = identity(Role.MANAGER)
    ensure_can_read(manager, SELF, MANAGER_TEAM)
    ensure_can_read(manager, REPORT, MANAGER_TEAM)


def test_manager_may_not_read_a_non_report() -> None:
    with pytest.raises(ForbiddenError) as exc:
        ensure_can_read(identity(Role.MANAGER), OTHER, MANAGER_TEAM)
    _assert_denied(exc)


def test_unlinked_manager_sees_only_the_resolved_empty_scope() -> None:
    with pytest.raises(ForbiddenError) as exc:
        ensure_can_read(identity(Role.MANAGER, employee_id=None), REPORT, ())
    _assert_denied(exc)


def test_finance_may_read_only_own() -> None:
    ensure_can_read(identity(Role.FINANCE), SELF, ())
    with pytest.raises(ForbiddenError) as exc:
        ensure_can_read(identity(Role.FINANCE), OTHER, ())
    _assert_denied(exc)


def test_finance_gets_no_team_scope() -> None:
    with pytest.raises(ForbiddenError) as exc:
        ensure_can_read(identity(Role.FINANCE), REPORT, MANAGER_TEAM)
    _assert_denied(exc)


@pytest.mark.parametrize("role", MANAGEMENT_ROLES)
@pytest.mark.parametrize("target", [SELF, REPORT, OTHER])
def test_management_roles_read_everyone(role: Role, target: UUID) -> None:
    ensure_can_read(identity(role, employee_id=None), target, ())
