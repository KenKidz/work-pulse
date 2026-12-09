from app.shared.errors import WorkPulseError


class GoalNotFoundError(WorkPulseError):
    status_code = 404
    code = "goal_not_found"

    def __init__(self) -> None:
        super().__init__("Goal not found")


class GoalNotDraftError(WorkPulseError):
    status_code = 409
    code = "goal_not_draft"

    def __init__(self) -> None:
        super().__init__("Goal is not a draft")


class GoalNotActiveError(WorkPulseError):
    status_code = 409
    code = "goal_not_active"

    def __init__(self) -> None:
        super().__init__("Goal is not active")


class GoalTerminalError(WorkPulseError):
    status_code = 409
    code = "goal_terminal"

    def __init__(self) -> None:
        super().__init__("Goal is completed or cancelled")


class ReviewNotFoundError(WorkPulseError):
    status_code = 404
    code = "review_not_found"

    def __init__(self) -> None:
        super().__init__("Review not found")


class ReviewIncompleteError(WorkPulseError):
    status_code = 409
    code = "review_incomplete"

    def __init__(self) -> None:
        super().__init__("Review is missing its rating")


class ReviewNotDraftError(WorkPulseError):
    status_code = 409
    code = "review_not_draft"

    def __init__(self) -> None:
        super().__init__("Review is not a draft")


class FeedbackProviderInvalidError(WorkPulseError):
    status_code = 409
    code = "feedback_provider_invalid"

    def __init__(self) -> None:
        super().__init__("Feedback provider is not valid for this review")


class FeedbackAlreadySubmittedError(WorkPulseError):
    status_code = 409
    code = "feedback_already_submitted"

    def __init__(self) -> None:
        super().__init__("Feedback has already been submitted")


class FeedbackAccessDeniedError(WorkPulseError):
    status_code = 403
    code = "feedback_access_denied"

    def __init__(self) -> None:
        super().__init__("Not allowed to view this feedback")


class SkillNotFoundError(WorkPulseError):
    status_code = 404
    code = "skill_not_found"

    def __init__(self) -> None:
        super().__init__("Skill not found")


class SkillNameTakenError(WorkPulseError):
    status_code = 409
    code = "skill_name_taken"

    def __init__(self) -> None:
        super().__init__("Skill name is already taken")


class SkillArchivedError(WorkPulseError):
    status_code = 409
    code = "skill_archived"

    def __init__(self) -> None:
        super().__init__("Skill is archived")


class EmployeeSkillExistsError(WorkPulseError):
    status_code = 409
    code = "employee_skill_exists"

    def __init__(self) -> None:
        super().__init__("Employee already has this skill")


class EmployeeNotActiveError(WorkPulseError):
    status_code = 409
    code = "employee_not_active"

    def __init__(self) -> None:
        super().__init__("Employee is not active")


class EmployeeNotFoundError(WorkPulseError):
    status_code = 404
    code = "employee_not_found"

    def __init__(self) -> None:
        super().__init__("Employee not found")


class PerformanceDeniedError(WorkPulseError):
    status_code = 403
    code = "performance_denied"

    def __init__(self) -> None:
        super().__init__("Not allowed to access performance")


class PerformanceValidationError(WorkPulseError):
    status_code = 422
    code = "validation_error"

    def __init__(self, message: str = "Request validation failed") -> None:
        super().__init__(message)
