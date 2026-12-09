from app.shared.errors import WorkPulseError


class LeaveOverlapsError(WorkPulseError):
    status_code = 409
    code = "leave_overlaps"

    def __init__(self) -> None:
        super().__init__("Leave request overlaps an existing request")


class LeaveNotPendingError(WorkPulseError):
    status_code = 409
    code = "leave_not_pending"

    def __init__(self) -> None:
        super().__init__("Leave request is not pending")


class LeaveInsufficientBalanceError(WorkPulseError):
    status_code = 409
    code = "leave_insufficient_balance"

    def __init__(self) -> None:
        super().__init__("Leave request exceeds the remaining balance")


class LeaveStartTooOldError(WorkPulseError):
    status_code = 409
    code = "leave_start_too_old"

    def __init__(self) -> None:
        super().__init__("Leave request start date is too old")


class EmployeeNotActiveError(WorkPulseError):
    status_code = 409
    code = "employee_not_active"

    def __init__(self) -> None:
        super().__init__("Employee is not active")


class LeaveRequestNotFoundError(WorkPulseError):
    status_code = 404
    code = "leave_request_not_found"

    def __init__(self) -> None:
        super().__init__("Leave request not found")


class LeaveTypeNotFoundError(WorkPulseError):
    status_code = 404
    code = "leave_type_not_found"

    def __init__(self) -> None:
        super().__init__("Leave type not found")
