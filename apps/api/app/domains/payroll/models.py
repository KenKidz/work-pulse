from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from uuid_utils.compat import uuid7

from app.infrastructure.postgres.base import Base

_PERIOD_CHECK = "period ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'"
_RUN_STATUS_CHECK = (
    "status IN ('queued', 'calculating', 'calculated', 'finalized', 'failed')"
)
_PAYSLIP_STATUS_CHECK = "status IN ('provisional', 'issued', 'superseded')"
_DEDUCTION_KIND_CHECK = "kind IN ('percent_of_base', 'fixed_amount')"


class PayrollConfig(Base):
    __tablename__ = "payroll_configs"
    __table_args__ = (
        UniqueConstraint("tenant_id", name="uq_payroll_configs_tenant_id"),
        CheckConstraint(
            "standard_monthly_hours > 0",
            name="standard_hours_positive",
        ),
        CheckConstraint(
            "overtime_multiplier > 0",
            name="multiplier_positive",
        ),
        CheckConstraint(
            "currency ~ '^[A-Z]{3}$'",
            name="currency_valid",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    standard_monthly_hours: Mapped[Decimal] = mapped_column(
        Numeric(8, 2), nullable=False
    )
    overtime_multiplier: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class PayrollDeductionLine(Base):
    __tablename__ = "payroll_deduction_lines"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "code", name="uq_payroll_deduction_lines_tenant_code"
        ),
        CheckConstraint(_DEDUCTION_KIND_CHECK, name="kind_valid"),
        CheckConstraint("value >= 0.01", name="value_positive"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class SalaryRecord(Base):
    __tablename__ = "salary_records"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "employee_id",
            "effective_from",
            name="uq_salary_records_tenant_employee_effective",
        ),
        CheckConstraint("amount >= 0.01", name="amount_positive"),
        CheckConstraint(
            "currency ~ '^[A-Z]{3}$'",
            name="currency_valid",
        ),
        Index(
            "ix_salary_records_tenant_effective",
            "tenant_id",
            "effective_from",
            "created_at",
            "id",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    employee_id: Mapped[UUID] = mapped_column(
        ForeignKey("employees.id"), nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    created_by: Mapped[UUID] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class PayrollRun(Base):
    __tablename__ = "payroll_runs"
    __table_args__ = (
        Index(
            "uq_payroll_runs_open_period",
            "tenant_id",
            "period",
            unique=True,
            postgresql_where=text("status <> 'finalized'"),
        ),
        Index("ix_payroll_runs_tenant_period", "tenant_id", "period"),
        Index("ix_payroll_runs_tenant_status", "tenant_id", "status"),
        Index(
            "ix_payroll_runs_queued",
            "created_at",
            "id",
            postgresql_where=text("status = 'queued'"),
        ),
        CheckConstraint(_PERIOD_CHECK, name="period_valid"),
        CheckConstraint(_RUN_STATUS_CHECK, name="status_valid"),
        CheckConstraint("employee_count >= 0", name="employee_count_nonnegative"),
        CheckConstraint("skipped_count >= 0", name="skipped_count_nonnegative"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    employee_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    skipped_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    skipped: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    totals_base: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    totals_overtime_pay: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    totals_bonuses: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    totals_deductions: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    totals_net: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    failed_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    calculated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    finalized_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    supersedes_run_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("payroll_runs.id"), nullable=True
    )
    superseded_by_run_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("payroll_runs.id"), nullable=True
    )
    created_by: Mapped[UUID] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class PayrollBonus(Base):
    __tablename__ = "payroll_bonuses"
    __table_args__ = (
        CheckConstraint("amount >= 0.01", name="amount_positive"),
        Index(
            "ix_payroll_bonuses_tenant_run",
            "tenant_id",
            "run_id",
            "employee_id",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    run_id: Mapped[UUID] = mapped_column(ForeignKey("payroll_runs.id"), nullable=False)
    employee_id: Mapped[UUID] = mapped_column(
        ForeignKey("employees.id"), nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    note: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_by: Mapped[UUID] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class PayrollTimesheet(Base):
    __tablename__ = "payroll_timesheets"
    __table_args__ = (
        UniqueConstraint(
            "run_id",
            "employee_id",
            name="uq_payroll_timesheets_run_employee",
        ),
        Index("ix_payroll_timesheets_tenant_run", "tenant_id", "run_id"),
        CheckConstraint(_PERIOD_CHECK, name="period_valid"),
        CheckConstraint("worked_hours >= 0", name="worked_hours_nonnegative"),
        CheckConstraint("overtime_hours >= 0", name="overtime_hours_nonnegative"),
        CheckConstraint("leave_days >= 0", name="leave_days_nonnegative"),
        CheckConstraint("attendance_days >= 0", name="attendance_days_nonnegative"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    run_id: Mapped[UUID] = mapped_column(ForeignKey("payroll_runs.id"), nullable=False)
    employee_id: Mapped[UUID] = mapped_column(
        ForeignKey("employees.id"), nullable=False
    )
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    worked_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    overtime_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    overtime_rows: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    leave_days: Mapped[int] = mapped_column(Integer, nullable=False)
    attendance_days: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Payslip(Base):
    __tablename__ = "payslips"
    __table_args__ = (
        UniqueConstraint("run_id", "employee_id", name="uq_payslips_run_employee"),
        Index(
            "ix_payslips_tenant_employee_period",
            "tenant_id",
            "employee_id",
            "period",
        ),
        Index("ix_payslips_tenant_run", "tenant_id", "run_id"),
        CheckConstraint(_PERIOD_CHECK, name="period_valid"),
        CheckConstraint(_PAYSLIP_STATUS_CHECK, name="status_valid"),
        CheckConstraint("base >= 0", name="base_nonnegative"),
        CheckConstraint("overtime_pay >= 0", name="overtime_pay_nonnegative"),
        CheckConstraint("bonuses >= 0", name="bonuses_nonnegative"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    run_id: Mapped[UUID] = mapped_column(ForeignKey("payroll_runs.id"), nullable=False)
    employee_id: Mapped[UUID] = mapped_column(
        ForeignKey("employees.id"), nullable=False
    )
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    base: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    overtime_pay: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    bonuses: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    net: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    issued_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class PayslipDeductionLine(Base):
    __tablename__ = "payslip_deduction_lines"
    __table_args__ = (
        UniqueConstraint(
            "payslip_id", "code", name="uq_payslip_deduction_lines_payslip_code"
        ),
        Index(
            "ix_payslip_deduction_lines_tenant_payslip",
            "tenant_id",
            "payslip_id",
        ),
        CheckConstraint(_DEDUCTION_KIND_CHECK, name="kind_valid"),
        CheckConstraint("value >= 0.01", name="value_positive"),
        CheckConstraint("amount >= 0", name="amount_nonnegative"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    payslip_id: Mapped[UUID] = mapped_column(ForeignKey("payslips.id"), nullable=False)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
