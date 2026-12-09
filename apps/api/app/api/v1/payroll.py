from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Query

from app.dependencies import IdentityDep, PayrollServiceDep
from app.domains.payroll.schemas import (
    PERIOD_PATTERN,
    BonusCreate,
    PayrollBonus,
    PayrollConfig,
    PayrollConfigUpdate,
    PayrollDeduction,
    PayrollDeductionCreate,
    PayrollDeductionUpdate,
    PayrollRun,
    PayrollRunCreate,
    PayrollRunListPage,
    PayrollRunStatus,
    Payslip,
    PayslipListPage,
    Salary,
    SalaryCreate,
    SalaryListPage,
    TimesheetListPage,
)
from app.shared.pagination import PageParamsDep

router = APIRouter()


def _now() -> datetime:
    return datetime.now(UTC)


@router.get(
    "/payroll/config",
    response_model=PayrollConfig,
    operation_id="getPayrollConfig",
)
async def get_payroll_config(
    identity: IdentityDep,
    service: PayrollServiceDep,
) -> PayrollConfig:
    return await service.get_config(identity, _now())


@router.put(
    "/payroll/config",
    response_model=PayrollConfig,
    operation_id="updatePayrollConfig",
)
async def update_payroll_config(
    payload: PayrollConfigUpdate,
    identity: IdentityDep,
    service: PayrollServiceDep,
) -> PayrollConfig:
    return await service.update_config(identity, payload, _now())


@router.get(
    "/payroll/deductions",
    response_model=list[PayrollDeduction],
    operation_id="listPayrollDeductions",
)
async def list_payroll_deductions(
    identity: IdentityDep,
    service: PayrollServiceDep,
) -> list[PayrollDeduction]:
    return list(await service.list_deductions(identity))


@router.post(
    "/payroll/deductions",
    response_model=PayrollDeduction,
    operation_id="createPayrollDeduction",
    status_code=201,
)
async def create_payroll_deduction(
    payload: PayrollDeductionCreate,
    identity: IdentityDep,
    service: PayrollServiceDep,
) -> PayrollDeduction:
    return await service.create_deduction(identity, payload, _now())


@router.patch(
    "/payroll/deductions/{id}",
    response_model=PayrollDeduction,
    operation_id="updatePayrollDeduction",
)
async def update_payroll_deduction(
    id: UUID,
    payload: PayrollDeductionUpdate,
    identity: IdentityDep,
    service: PayrollServiceDep,
) -> PayrollDeduction:
    return await service.update_deduction(identity, id, payload, _now())


@router.get(
    "/payroll/salaries",
    response_model=SalaryListPage,
    operation_id="listSalaries",
)
async def list_salaries(
    identity: IdentityDep,
    service: PayrollServiceDep,
    page: PageParamsDep,
    employee_id: UUID | None = Query(default=None),
) -> SalaryListPage:
    return await service.list_salaries(identity, employee_id=employee_id, page=page)


@router.post(
    "/payroll/salaries",
    response_model=Salary,
    operation_id="createSalary",
    status_code=201,
)
async def create_salary(
    payload: SalaryCreate,
    identity: IdentityDep,
    service: PayrollServiceDep,
) -> Salary:
    return await service.create_salary(identity, payload, _now())


@router.post(
    "/payroll/runs",
    response_model=PayrollRun,
    operation_id="createPayrollRun",
    status_code=201,
)
async def create_payroll_run(
    payload: PayrollRunCreate,
    identity: IdentityDep,
    service: PayrollServiceDep,
) -> PayrollRun:
    return await service.create_run(identity, payload, _now())


@router.post(
    "/payroll/runs/{id}/recalculate",
    response_model=PayrollRun,
    operation_id="recalculatePayrollRun",
)
async def recalculate_payroll_run(
    id: UUID,
    identity: IdentityDep,
    service: PayrollServiceDep,
) -> PayrollRun:
    return await service.recalculate_run(identity, id, _now())


@router.post(
    "/payroll/runs/{id}/finalize",
    response_model=PayrollRun,
    operation_id="finalizePayrollRun",
)
async def finalize_payroll_run(
    id: UUID,
    identity: IdentityDep,
    service: PayrollServiceDep,
) -> PayrollRun:
    return await service.finalize_run(identity, id, _now())


@router.post(
    "/payroll/runs/{id}/bonuses",
    response_model=PayrollBonus,
    operation_id="createRunBonus",
    status_code=201,
)
async def create_run_bonus(
    id: UUID,
    payload: BonusCreate,
    identity: IdentityDep,
    service: PayrollServiceDep,
) -> PayrollBonus:
    return await service.create_bonus(identity, id, payload, _now())


@router.get(
    "/payroll/runs",
    response_model=PayrollRunListPage,
    operation_id="listPayrollRuns",
)
async def list_payroll_runs(
    identity: IdentityDep,
    service: PayrollServiceDep,
    page: PageParamsDep,
    period: str | None = Query(default=None, pattern=PERIOD_PATTERN),
    status: PayrollRunStatus | None = Query(default=None),
) -> PayrollRunListPage:
    return await service.list_runs(identity, period=period, status=status, page=page)


@router.get(
    "/payroll/runs/{id}",
    response_model=PayrollRun,
    operation_id="getPayrollRun",
)
async def get_payroll_run(
    id: UUID,
    identity: IdentityDep,
    service: PayrollServiceDep,
) -> PayrollRun:
    return await service.get_run(identity, id)


@router.get(
    "/payroll/runs/{id}/timesheets",
    response_model=TimesheetListPage,
    operation_id="listRunTimesheets",
)
async def list_run_timesheets(
    id: UUID,
    identity: IdentityDep,
    service: PayrollServiceDep,
    page: PageParamsDep,
) -> TimesheetListPage:
    return await service.list_run_timesheets(identity, id, page)


@router.get(
    "/payroll/runs/{id}/payslips",
    response_model=PayslipListPage,
    operation_id="listRunPayslips",
)
async def list_run_payslips(
    id: UUID,
    identity: IdentityDep,
    service: PayrollServiceDep,
    page: PageParamsDep,
) -> PayslipListPage:
    return await service.list_run_payslips(identity, id, page)


@router.get(
    "/payroll/payslips",
    response_model=PayslipListPage,
    operation_id="listMyPayslips",
)
async def list_my_payslips(
    identity: IdentityDep,
    service: PayrollServiceDep,
    page: PageParamsDep,
) -> PayslipListPage:
    return await service.list_my_payslips(identity, page)


@router.get(
    "/payroll/payslips/{id}",
    response_model=Payslip,
    operation_id="getPayslip",
)
async def get_payslip(
    id: UUID,
    identity: IdentityDep,
    service: PayrollServiceDep,
) -> Payslip:
    return await service.get_payslip(identity, id)
