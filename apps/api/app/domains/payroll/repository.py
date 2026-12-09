from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Protocol
from uuid import UUID

from pydantic import BaseModel

from app.domains.payroll.calculation import CalculatedPayslip
from app.domains.payroll.schemas import (
    PayrollBonus,
    PayrollConfig,
    PayrollDeduction,
    PayrollDeductionKind,
    PayrollRun,
    PayrollRunStatus,
    Payslip,
    PayslipStatus,
    Salary,
    Timesheet,
)
from app.shared.pagination import PageParams


class PayrollRunFilters(BaseModel):
    period: str | None = None
    status: PayrollRunStatus | None = None


@dataclass(frozen=True, slots=True)
class RunTimesheet:
    timesheet: Timesheet
    overtime_rows: Sequence["OvertimeHoursRow"] = ()


@dataclass(frozen=True, slots=True)
class IssuedPayslipRef:
    payslip_id: UUID
    employee_id: UUID


class PayrollRepository(Protocol):
    async def get_config(self, tenant_id: UUID) -> PayrollConfig | None: ...

    async def create_config_if_absent(
        self,
        tenant_id: UUID,
        *,
        currency: str,
        standard_monthly_hours: Decimal,
        overtime_multiplier: Decimal,
        now: datetime,
    ) -> PayrollConfig: ...

    async def update_config_fields(
        self,
        tenant_id: UUID,
        *,
        currency: str | None = None,
        standard_monthly_hours: Decimal | None = None,
        overtime_multiplier: Decimal | None = None,
        now: datetime,
    ) -> PayrollConfig | None: ...

    async def list_deductions(self, tenant_id: UUID) -> Sequence[PayrollDeduction]: ...

    async def get_deduction(
        self, tenant_id: UUID, deduction_id: UUID
    ) -> PayrollDeduction | None: ...

    async def deduction_code_taken(
        self, tenant_id: UUID, code: str, exclude_id: UUID | None = None
    ) -> bool: ...

    async def add_deduction(
        self,
        tenant_id: UUID,
        deduction_id: UUID,
        *,
        code: str,
        name: str,
        kind: PayrollDeductionKind,
        value: Decimal,
        active: bool,
        now: datetime,
    ) -> PayrollDeduction: ...

    async def update_deduction(
        self,
        tenant_id: UUID,
        deduction_id: UUID,
        *,
        name: str | None = None,
        kind: PayrollDeductionKind | None = None,
        value: Decimal | None = None,
        active: bool | None = None,
        now: datetime,
    ) -> PayrollDeduction | None: ...

    async def list_salaries(
        self,
        tenant_id: UUID,
        *,
        employee_id: UUID | None,
        page: PageParams,
    ) -> tuple[Sequence[Salary], int]: ...

    async def add_salary(
        self,
        tenant_id: UUID,
        salary_id: UUID,
        *,
        employee_id: UUID,
        amount: Decimal,
        currency: str,
        effective_from: date,
        created_by: UUID,
        now: datetime,
    ) -> Salary: ...

    async def salary_effective_date_taken(
        self, tenant_id: UUID, employee_id: UUID, effective_from: date
    ) -> bool: ...

    async def list_salary_history(
        self, tenant_id: UUID, employee_ids: Sequence[UUID]
    ) -> Sequence[Salary]: ...

    async def employee_exists(self, tenant_id: UUID, employee_id: UUID) -> bool: ...

    async def add_run(
        self,
        tenant_id: UUID,
        run_id: UUID,
        *,
        period: str,
        created_by: UUID,
        supersedes_run_id: UUID | None,
        now: datetime,
    ) -> PayrollRun: ...

    async def get_run(self, tenant_id: UUID, run_id: UUID) -> PayrollRun | None: ...

    async def lock_run(self, tenant_id: UUID, run_id: UUID) -> PayrollRun | None: ...

    async def list_runs(
        self, tenant_id: UUID, filters: PayrollRunFilters, page: PageParams
    ) -> tuple[Sequence[PayrollRun], int]: ...

    async def open_run_for_period(
        self, tenant_id: UUID, period: str
    ) -> PayrollRun | None: ...

    async def latest_finalized_run(
        self, tenant_id: UUID, period: str
    ) -> PayrollRun | None: ...

    async def list_employees_in_scope(
        self, tenant_id: UUID, period_start: date, period_end: date
    ) -> Sequence[UUID]: ...

    async def tenant_id_for_run(self, run_id: UUID) -> UUID | None: ...

    async def queued_run_ids(self, limit: int) -> Sequence[UUID]: ...

    async def update_run(
        self, tenant_id: UUID, run_id: UUID, **changes: Any
    ) -> PayrollRun | None: ...

    async def transition_run(
        self,
        tenant_id: UUID,
        run_id: UUID,
        *,
        from_statuses: Sequence[PayrollRunStatus],
        to_status: PayrollRunStatus,
        now: datetime,
        **changes: Any,
    ) -> PayrollRun | None: ...

    async def add_bonus(
        self,
        tenant_id: UUID,
        bonus_id: UUID,
        *,
        run_id: UUID,
        employee_id: UUID,
        amount: Decimal,
        note: str | None,
        created_by: UUID,
        now: datetime,
    ) -> PayrollBonus: ...

    async def list_bonuses(
        self, tenant_id: UUID, run_id: UUID
    ) -> Sequence[PayrollBonus]: ...

    async def payslip_exists(
        self, tenant_id: UUID, run_id: UUID, employee_id: UUID
    ) -> bool: ...

    async def replace_run_results(
        self,
        tenant_id: UUID,
        run_id: UUID,
        *,
        timesheets: Sequence[RunTimesheet],
        payslips: Sequence[CalculatedPayslip],
        now: datetime,
    ) -> bool: ...

    async def list_run_overtime_rows(
        self, tenant_id: UUID, run_id: UUID
    ) -> Sequence["OvertimeHoursRow"]: ...

    async def mark_payslips_issued(
        self, tenant_id: UUID, run_id: UUID, now: datetime
    ) -> Sequence[IssuedPayslipRef]: ...

    async def supersede_payslips(
        self, tenant_id: UUID, run_id: UUID, now: datetime
    ) -> int: ...

    async def list_run_timesheets(
        self, tenant_id: UUID, run_id: UUID, page: PageParams
    ) -> tuple[Sequence[Timesheet], int]: ...

    async def list_run_payslips(
        self, tenant_id: UUID, run_id: UUID, page: PageParams
    ) -> tuple[Sequence[Payslip], int]: ...

    async def list_employee_payslips(
        self,
        tenant_id: UUID,
        employee_id: UUID,
        page: PageParams,
        *,
        statuses: Sequence[PayslipStatus] | None = None,
    ) -> tuple[Sequence[Payslip], int]: ...

    async def get_payslip(
        self, tenant_id: UUID, payslip_id: UUID
    ) -> Payslip | None: ...


@dataclass(frozen=True, slots=True)
class OvertimeHoursRow:
    overtime_id: UUID
    employee_id: UUID
    hours: Decimal


class OvertimeHoursPort(Protocol):
    async def verified_hours(
        self, tenant_id: UUID, period: str
    ) -> Sequence[OvertimeHoursRow]: ...

    async def mark_included(
        self,
        tenant_id: UUID,
        rows: Sequence[OvertimeHoursRow],
        run_id: UUID,
    ) -> int: ...


class AttendanceHoursPort(Protocol):
    async def worked_hours(
        self,
        tenant_id: UUID,
        employee_ids: Sequence[UUID],
        period: str,
    ) -> Mapping[UUID, Decimal]: ...

    async def attendance_days(
        self,
        tenant_id: UUID,
        employee_ids: Sequence[UUID],
        period: str,
    ) -> Mapping[UUID, int]: ...


class LeaveDaysPort(Protocol):
    async def approved_leave_days(
        self,
        tenant_id: UUID,
        employee_ids: Sequence[UUID],
        period: str,
    ) -> Mapping[UUID, int]: ...


class NoOvertimeHoursPort:
    async def verified_hours(
        self, tenant_id: UUID, period: str
    ) -> Sequence[OvertimeHoursRow]:
        return ()

    async def mark_included(
        self,
        tenant_id: UUID,
        rows: Sequence[OvertimeHoursRow],
        run_id: UUID,
    ) -> int:
        return 0


class NoAttendanceHoursPort:
    async def worked_hours(
        self, tenant_id: UUID, employee_ids: Sequence[UUID], period: str
    ) -> Mapping[UUID, Decimal]:
        return {employee_id: Decimal("0.00") for employee_id in employee_ids}

    async def attendance_days(
        self, tenant_id: UUID, employee_ids: Sequence[UUID], period: str
    ) -> Mapping[UUID, int]:
        return {employee_id: 0 for employee_id in employee_ids}


class NoLeaveDaysPort:
    async def approved_leave_days(
        self, tenant_id: UUID, employee_ids: Sequence[UUID], period: str
    ) -> Mapping[UUID, int]:
        return {employee_id: 0 for employee_id in employee_ids}
