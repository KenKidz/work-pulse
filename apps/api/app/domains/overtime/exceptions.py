from app.shared.errors import WorkPulseError


class OvertimeOverlapsError(WorkPulseError):
    status_code = 409
    code = "overtime_overlaps"

    def __init__(self) -> None:
        super().__init__("Overtime request overlaps an open request on that date")


class OvertimeWorkDateInFutureError(WorkPulseError):
    status_code = 409
    code = "overtime_work_date_in_future"

    def __init__(self) -> None:
        super().__init__("Overtime work date is in the future")


class OvertimeNotRequestedError(WorkPulseError):
    status_code = 409
    code = "overtime_not_requested"

    def __init__(self) -> None:
        super().__init__("Overtime request is not awaiting manager approval")


class OvertimeNotManagerApprovedError(WorkPulseError):
    status_code = 409
    code = "overtime_not_manager_approved"

    def __init__(self) -> None:
        super().__init__("Overtime request is not awaiting HR verification")


class OvertimeNotOpenError(WorkPulseError):
    status_code = 409
    code = "overtime_not_open"

    def __init__(self) -> None:
        super().__init__("Overtime request is not open for this transition")


class EmployeeNotActiveError(WorkPulseError):
    status_code = 409
    code = "employee_not_active"

    def __init__(self) -> None:
        super().__init__("Employee is not active")


class OvertimeRequestNotFoundError(WorkPulseError):
    status_code = 404
    code = "overtime_request_not_found"

    def __init__(self) -> None:
        super().__init__("Overtime request not found")


class EmployeeNotFoundError(WorkPulseError):
    status_code = 404
    code = "employee_not_found"

    def __init__(self) -> None:
        super().__init__("Employee not found")
