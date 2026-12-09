from calendar import monthrange
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Context, Decimal, localcontext
from uuid import UUID

from pydantic import BaseModel

from app.domains.payroll.schemas import (
    PayrollDeduction,
    PayrollDeductionKind,
    PayrollRunSkip,
    PayrollRunSkipReason,
    PayrollRunTotals,
)

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
_PRECISION = 28

_CONTEXT = Context(prec=_PRECISION, rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class SalaryPoint:
    amount: Decimal
    effective_from: date


@dataclass(frozen=True, slots=True)
class EmployeePayrollInput:
    employee_id: UUID
    salaries: Sequence[SalaryPoint] = ()
    overtime_hours: Decimal = ZERO
    bonuses: Sequence[Decimal] = ()


class CalculatedDeductionLine(BaseModel):
    code: str
    name: str
    kind: PayrollDeductionKind
    value: Decimal
    amount: Decimal


class CalculatedPayslip(BaseModel):
    employee_id: UUID
    period: str
    base: Decimal
    overtime_pay: Decimal
    bonuses: Decimal
    deductions: list[CalculatedDeductionLine]
    net: Decimal


class CalculationResult(BaseModel):
    payslips: list[CalculatedPayslip]
    totals: PayrollRunTotals
    skipped: list[PayrollRunSkip]


def period_start(period: str) -> date:
    try:
        year_text, month_text = period.split("-", 1)
        year, month = int(year_text), int(month_text)
        return date(year, month, 1)
    except (ValueError, TypeError):
        raise ValueError(f"Invalid payroll period: {period!r}") from None


def period_end(period: str) -> date:
    try:
        year_text, month_text = period.split("-", 1)
        year, month = int(year_text), int(month_text)
        return date(year, month, monthrange(year, month)[1])
    except (ValueError, TypeError):
        raise ValueError(f"Invalid payroll period: {period!r}") from None


def salary_for(
    salaries: Sequence[SalaryPoint], period_last_day: date
) -> SalaryPoint | None:
    eligible = [point for point in salaries if point.effective_from <= period_last_day]
    if not eligible:
        return None
    return max(eligible, key=lambda point: (point.effective_from, point.amount))


def calculate_run_inputs(
    *,
    period: str,
    employees: Sequence[EmployeePayrollInput],
    deductions: Sequence[PayrollDeduction],
    standard_monthly_hours: Decimal,
    overtime_multiplier: Decimal,
) -> CalculationResult:
    if standard_monthly_hours <= ZERO:
        raise ValueError("standard_monthly_hours must be greater than zero")
    if overtime_multiplier <= ZERO:
        raise ValueError("overtime_multiplier must be greater than zero")

    end = period_end(period)
    active_rules = sorted(
        (rule for rule in deductions if rule.active),
        key=lambda rule: (rule.code, str(rule.id)),
    )

    payslips: list[CalculatedPayslip] = []
    skipped: list[PayrollRunSkip] = []

    with localcontext(_CONTEXT):
        for employee in sorted(employees, key=lambda item: str(item.employee_id)):
            salary = salary_for(employee.salaries, end)
            if salary is None:
                skipped.append(
                    PayrollRunSkip(
                        employee_id=employee.employee_id,
                        reason=PayrollRunSkipReason.NO_SALARY,
                    )
                )
                continue

            base = _money(salary.amount)
            hourly_rate = base / standard_monthly_hours
            overtime_pay = _money(
                employee.overtime_hours * hourly_rate * overtime_multiplier
            )
            bonuses = _money(sum(employee.bonuses, ZERO))

            lines = [_deduction_line(rule, base) for rule in active_rules]
            net = _money(
                base
                + overtime_pay
                + bonuses
                - sum((line.amount for line in lines), ZERO)
            )

            payslips.append(
                CalculatedPayslip(
                    employee_id=employee.employee_id,
                    period=period,
                    base=base,
                    overtime_pay=overtime_pay,
                    bonuses=bonuses,
                    deductions=lines,
                    net=net,
                )
            )

    totals = PayrollRunTotals(
        base=_money(sum((payslip.base for payslip in payslips), ZERO)),
        overtime_pay=_money(sum((payslip.overtime_pay for payslip in payslips), ZERO)),
        bonuses=_money(sum((payslip.bonuses for payslip in payslips), ZERO)),
        deductions=_money(
            sum(
                (line.amount for payslip in payslips for line in payslip.deductions),
                ZERO,
            )
        ),
        net=_money(sum((payslip.net for payslip in payslips), ZERO)),
    )
    return CalculationResult(payslips=payslips, totals=totals, skipped=skipped)


def _deduction_line(rule: PayrollDeduction, base: Decimal) -> CalculatedDeductionLine:
    if rule.kind is PayrollDeductionKind.PERCENT_OF_BASE:
        amount = base * rule.value / Decimal(100)
    else:
        amount = rule.value
    return CalculatedDeductionLine(
        code=rule.code,
        name=rule.name,
        kind=rule.kind,
        value=_money(rule.value),
        amount=_money(amount),
    )


def _money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)
