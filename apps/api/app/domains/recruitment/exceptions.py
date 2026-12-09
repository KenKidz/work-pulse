from app.shared.errors import WorkPulseError


class JobNotFoundError(WorkPulseError):
    status_code = 404
    code = "job_not_found"

    def __init__(self) -> None:
        super().__init__("Job not found")


class CandidateNotFoundError(WorkPulseError):
    status_code = 404
    code = "candidate_not_found"

    def __init__(self) -> None:
        super().__init__("Candidate not found")


class InterviewNotFoundError(WorkPulseError):
    status_code = 404
    code = "interview_not_found"

    def __init__(self) -> None:
        super().__init__("Interview not found")


class InterviewerNotFoundError(WorkPulseError):
    status_code = 404
    code = "interviewer_not_found"

    def __init__(self) -> None:
        super().__init__("Interviewer not found")


class JobNotDraftError(WorkPulseError):
    status_code = 409
    code = "job_not_draft"

    def __init__(self) -> None:
        super().__init__("Job is not a draft")


class JobNotOpenError(WorkPulseError):
    status_code = 409
    code = "job_not_open"

    def __init__(self) -> None:
        super().__init__("Job is not open")


class JobOpeningsFilledError(WorkPulseError):
    status_code = 409
    code = "job_openings_filled"

    def __init__(self) -> None:
        super().__init__("Job has no free openings")


class CandidateAlreadyAppliedError(WorkPulseError):
    status_code = 409
    code = "candidate_already_applied"

    def __init__(self) -> None:
        super().__init__("Candidate already applied to this job")


class CandidateStageConflictError(WorkPulseError):
    status_code = 409
    code = "candidate_stage_conflict"

    def __init__(self) -> None:
        super().__init__("Candidate is not in the required stage")


class CandidateNotOpenError(WorkPulseError):
    status_code = 409
    code = "candidate_not_open"

    def __init__(self) -> None:
        super().__init__("Candidate is no longer open")


class InterviewNotScheduledError(WorkPulseError):
    status_code = 409
    code = "interview_not_scheduled"

    def __init__(self) -> None:
        super().__init__("Interview is not scheduled")


class InterviewerNotActiveError(WorkPulseError):
    status_code = 409
    code = "interviewer_not_active"

    def __init__(self) -> None:
        super().__init__("Interviewer is not an active employee")


class RecruitmentDeniedError(WorkPulseError):
    status_code = 403
    code = "recruitment_denied"

    def __init__(self) -> None:
        super().__init__("Not allowed to access recruitment")


class HireDateInFutureError(WorkPulseError):
    status_code = 422
    code = "validation_error"

    def __init__(self) -> None:
        super().__init__("Hire date is in the future")
