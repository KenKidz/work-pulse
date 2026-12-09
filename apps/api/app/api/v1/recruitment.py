from datetime import UTC, date, datetime
from uuid import UUID

from fastapi import APIRouter, Query

from app.dependencies import IdentityDep, RecruitmentServiceDep
from app.domains.recruitment.schemas import (
    Candidate,
    CandidateCreate,
    CandidateDecision,
    CandidateDetail,
    CandidateListPage,
    CandidateStatus,
    CandidateUpdate,
    HireCandidate,
    Interview,
    InterviewFeedback,
    InterviewListPage,
    InterviewSchedule,
    InterviewStatus,
    InterviewUpdate,
    Job,
    JobCreate,
    JobListPage,
    JobStatus,
    JobUpdate,
)
from app.shared.pagination import PageParamsDep

router = APIRouter()


def _now() -> datetime:
    return datetime.now(UTC)


@router.post(
    "/recruitment/jobs",
    response_model=Job,
    operation_id="createJob",
    status_code=201,
)
async def create_job(
    payload: JobCreate,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> Job:
    return await service.create_job(identity, payload, _now())


@router.get(
    "/recruitment/jobs",
    response_model=JobListPage,
    operation_id="listJobs",
)
async def list_jobs(
    identity: IdentityDep,
    service: RecruitmentServiceDep,
    page: PageParamsDep,
    status: JobStatus | None = Query(default=None),
    q: str | None = Query(default=None),
    department_id: UUID | None = Query(default=None),
) -> JobListPage:
    return await service.list_jobs(
        identity,
        status=status,
        q=q,
        department_id=department_id,
        page=page,
    )


@router.get(
    "/recruitment/jobs/{job_id}",
    response_model=Job,
    operation_id="getJob",
)
async def get_job(
    job_id: UUID,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> Job:
    return await service.get_job(identity, job_id)


@router.patch(
    "/recruitment/jobs/{job_id}",
    response_model=Job,
    operation_id="updateJob",
)
async def update_job(
    job_id: UUID,
    payload: JobUpdate,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> Job:
    return await service.update_job(identity, job_id, payload, _now())


@router.post(
    "/recruitment/jobs/{job_id}/open",
    response_model=Job,
    operation_id="openJob",
)
async def open_job(
    job_id: UUID,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> Job:
    return await service.open_job(identity, job_id, _now())


@router.post(
    "/recruitment/jobs/{job_id}/close",
    response_model=Job,
    operation_id="closeJob",
)
async def close_job(
    job_id: UUID,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> Job:
    return await service.close_job(identity, job_id, _now())


@router.post(
    "/recruitment/jobs/{job_id}/candidates",
    response_model=Candidate,
    operation_id="createCandidate",
    status_code=201,
)
async def create_candidate(
    job_id: UUID,
    payload: CandidateCreate,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> Candidate:
    return await service.create_candidate(identity, job_id, payload, _now())


@router.get(
    "/recruitment/candidates",
    response_model=CandidateListPage,
    operation_id="listCandidates",
)
async def list_candidates(
    identity: IdentityDep,
    service: RecruitmentServiceDep,
    page: PageParamsDep,
    job_id: UUID | None = Query(default=None),
    status: CandidateStatus | None = Query(default=None),
    q: str | None = Query(default=None),
) -> CandidateListPage:
    return await service.list_candidates(
        identity,
        job_id=job_id,
        status=status,
        q=q,
        page=page,
    )


@router.get(
    "/recruitment/candidates/{candidate_id}",
    response_model=CandidateDetail,
    operation_id="getCandidate",
)
async def get_candidate(
    candidate_id: UUID,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> CandidateDetail:
    return await service.get_candidate(identity, candidate_id)


@router.patch(
    "/recruitment/candidates/{candidate_id}",
    response_model=Candidate,
    operation_id="updateCandidate",
)
async def update_candidate(
    candidate_id: UUID,
    payload: CandidateUpdate,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> Candidate:
    return await service.update_candidate(identity, candidate_id, payload, _now())


@router.post(
    "/recruitment/candidates/{candidate_id}/advance",
    response_model=Candidate,
    operation_id="advanceCandidate",
)
async def advance_candidate(
    candidate_id: UUID,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> Candidate:
    return await service.advance_candidate(identity, candidate_id, _now())


@router.post(
    "/recruitment/candidates/{candidate_id}/reject",
    response_model=Candidate,
    operation_id="rejectCandidate",
)
async def reject_candidate(
    candidate_id: UUID,
    payload: CandidateDecision,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> Candidate:
    return await service.reject_candidate(identity, candidate_id, payload, _now())


@router.post(
    "/recruitment/candidates/{candidate_id}/withdraw",
    response_model=Candidate,
    operation_id="withdrawCandidate",
)
async def withdraw_candidate(
    candidate_id: UUID,
    payload: CandidateDecision,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> Candidate:
    return await service.withdraw_candidate(identity, candidate_id, payload, _now())


@router.post(
    "/recruitment/candidates/{candidate_id}/hire",
    response_model=CandidateDetail,
    operation_id="hireCandidate",
)
async def hire_candidate(
    candidate_id: UUID,
    payload: HireCandidate,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> CandidateDetail:
    return await service.hire_candidate(identity, candidate_id, payload, _now())


@router.post(
    "/recruitment/candidates/{candidate_id}/interviews",
    response_model=Interview,
    operation_id="scheduleInterview",
    status_code=201,
)
async def schedule_interview(
    candidate_id: UUID,
    payload: InterviewSchedule,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> Interview:
    return await service.schedule_interview(identity, candidate_id, payload, _now())


@router.get(
    "/recruitment/interviews",
    response_model=InterviewListPage,
    operation_id="listInterviews",
)
async def list_interviews(
    identity: IdentityDep,
    service: RecruitmentServiceDep,
    page: PageParamsDep,
    candidate_id: UUID | None = Query(default=None),
    job_id: UUID | None = Query(default=None),
    status: InterviewStatus | None = Query(default=None),
    mine: bool = Query(default=False),
    interviewer_id: UUID | None = Query(default=None),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
) -> InterviewListPage:
    return await service.list_interviews(
        identity,
        candidate_id=candidate_id,
        job_id=job_id,
        status=status,
        mine=mine,
        interviewer_id=interviewer_id,
        scheduled_from=from_date,
        scheduled_to=to_date,
        page=page,
    )


@router.patch(
    "/recruitment/interviews/{interview_id}",
    response_model=Interview,
    operation_id="updateInterview",
)
async def update_interview(
    interview_id: UUID,
    payload: InterviewUpdate,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> Interview:
    return await service.update_interview(identity, interview_id, payload, _now())


@router.post(
    "/recruitment/interviews/{interview_id}/complete",
    response_model=Interview,
    operation_id="completeInterview",
)
async def complete_interview(
    interview_id: UUID,
    payload: InterviewFeedback,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> Interview:
    return await service.complete_interview(identity, interview_id, payload, _now())


@router.post(
    "/recruitment/interviews/{interview_id}/cancel",
    response_model=Interview,
    operation_id="cancelInterview",
)
async def cancel_interview(
    interview_id: UUID,
    payload: CandidateDecision,
    identity: IdentityDep,
    service: RecruitmentServiceDep,
) -> Interview:
    return await service.cancel_interview(identity, interview_id, payload, _now())
