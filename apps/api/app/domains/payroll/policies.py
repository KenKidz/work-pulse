from uuid import UUID

from app.domains.payroll.exceptions import (
    PayrollNotFoundError,
    PayrollRunNotFoundError,
    PayslipNotFoundError,
)
from app.shared.errors import ForbiddenError
from app.shared.identity import Identity, Role

PAYROLL_OPERATOR_ROLES = frozenset({Role.FINANCE, Role.ADMIN, Role.SUPER_ADMIN})

PAYROLL_VIEW_ROLES = frozenset({Role.HR, Role.FINANCE, Role.ADMIN, Role.SUPER_ADMIN})


def ensure_can_configure(identity: Identity) -> None:
    if identity.role not in PAYROLL_OPERATOR_ROLES:
        raise ForbiddenError("Not allowed to configure payroll")


def ensure_can_run(identity: Identity) -> None:
    if identity.role not in PAYROLL_OPERATOR_ROLES:
        raise ForbiddenError("Not allowed to run payroll")


def ensure_can_view_runs(identity: Identity) -> None:
    if identity.role not in PAYROLL_VIEW_ROLES:
        raise PayrollRunNotFoundError()


def ensure_can_view_payroll(identity: Identity) -> None:
    if identity.role not in PAYROLL_VIEW_ROLES:
        raise PayrollNotFoundError()


def ensure_can_view_provisional_payslip(identity: Identity) -> None:
    if identity.role not in PAYROLL_VIEW_ROLES:
        raise PayslipNotFoundError()


def ensure_can_view_payslip(identity: Identity, employee_id: UUID) -> None:
    if identity.role in PAYROLL_VIEW_ROLES:
        return
    if identity.employee_id is not None and identity.employee_id == employee_id:
        return
    raise PayslipNotFoundError()
