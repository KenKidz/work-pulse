from app.shared.errors import WorkPulseError


class ReportsError(WorkPulseError):
    status_code = 500
    code = "reports_error"


class ReportsUnavailableError(ReportsError):
    status_code = 503
    code = "reports_unavailable"

    def __init__(self, message: str = "Reports are temporarily unavailable") -> None:
        super().__init__(message)


__all__ = ["ReportsError", "ReportsUnavailableError"]
