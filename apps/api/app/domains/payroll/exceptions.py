from app.shared.errors import WorkPulseError


class PayrollPeriodNotClosedError(WorkPulseError):
    status_code = 409
    code = "payroll_period_not_closed"

    def __init__(self) -> None:
        super().__init__("Payroll period has not ended")


class PayrollPeriodOpenError(WorkPulseError):
    status_code = 409
    code = "payroll_period_open"

    def __init__(self) -> None:
        super().__init__("A payroll run for this period is still open")


class PayrollRunNotCalculatedError(WorkPulseError):
    status_code = 409
    code = "payroll_run_not_calculated"

    def __init__(self) -> None:
        super().__init__("Payroll run is not calculated")


class PayrollRunFinalizedError(WorkPulseError):
    status_code = 409
    code = "payroll_run_finalized"

    def __init__(self) -> None:
        super().__init__("Payroll run is finalized")


class PayrollEmployeeNotInRunError(WorkPulseError):
    status_code = 409
    code = "payroll_employee_not_in_run"

    def __init__(self) -> None:
        super().__init__("Employee is not part of this payroll run")


class PayrollRunStaleError(WorkPulseError):
    status_code = 409
    code = "payroll_run_stale"

    def __init__(self) -> None:
        super().__init__("Payroll run inputs changed; recalculate before finalizing")


class SalaryEffectiveDateTakenError(WorkPulseError):
    status_code = 409
    code = "salary_effective_date_taken"

    def __init__(self) -> None:
        super().__init__("Salary effective date already taken")


class PayrollDeductionCodeTakenError(WorkPulseError):
    status_code = 409
    code = "payroll_deduction_code_taken"

    def __init__(self) -> None:
        super().__init__("Payroll deduction code already taken")


class InvalidPayrollDeductionValueError(WorkPulseError):
    status_code = 422
    code = "validation_error"

    def __init__(self) -> None:
        super().__init__("Deduction value is invalid for its kind")


class PayrollNotFoundError(WorkPulseError):
    status_code = 404
    code = "payroll_not_found"

    def __init__(self) -> None:
        super().__init__("Payroll data not found")


class PayrollRunNotFoundError(WorkPulseError):
    status_code = 404
    code = "payroll_run_not_found"

    def __init__(self) -> None:
        super().__init__("Payroll run not found")


class PayslipNotFoundError(WorkPulseError):
    status_code = 404
    code = "payslip_not_found"

    def __init__(self) -> None:
        super().__init__("Payslip not found")


class PayrollDeductionNotFoundError(WorkPulseError):
    status_code = 404
    code = "payroll_deduction_not_found"

    def __init__(self) -> None:
        super().__init__("Payroll deduction not found")


class EmployeeNotFoundError(WorkPulseError):
    status_code = 404
    code = "employee_not_found"

    def __init__(self) -> None:
        super().__init__("Employee not found")
