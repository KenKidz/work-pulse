from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Protocol
from uuid import UUID

from pydantic import BaseModel

from app.domains.recruitment.schemas import (
    Candidate,
    CandidateRejectedFrom,
    CandidateSource,
    CandidateStatus,
    Interview,
    InterviewStatus,
    Job,
    JobStatus,
)
from app.shared.pagination import PageParams


class JobFilters(BaseModel):
    status: JobStatus | None = None
    q: str | None = None
    department_id: UUID | None = None
    visible_job_ids: Sequence[UUID] | None = None


class CandidateFilters(BaseModel):
    job_id: UUID | None = None
    status: CandidateStatus | None = None
    q: str | None = None
    visible_candidate_ids: Sequence[UUID] | None = None


class InterviewFilters(BaseModel):
    candidate_id: UUID | None = None
    job_id: UUID | None = None
    status: InterviewStatus | None = None
    interviewer_id: UUID | None = None
    scheduled_from: date | None = None
    scheduled_to: date | None = None


@dataclass(frozen=True, slots=True)
class InterviewerFacts:
    active: bool


@dataclass(frozen=True, slots=True)
class EmployeeHirePayload:
    first_name: str
    last_name: str
    email: str
    phone: str | None
    department_id: UUID
    position_id: UUID
    location_id: UUID
    manager_id: UUID | None
    employment_type: str
    hired_at: date
    employee_code: str | None


class EmployeeHirePort(Protocol):
    async def create_employee(
        self,
        tenant_id: UUID,
        actor_id: UUID,
        payload: EmployeeHirePayload,
        now: datetime,
    ) -> UUID: ...


class RecruitmentRepository(Protocol):
    async def visible_job_ids(
        self, tenant_id: UUID, employee_id: UUID
    ) -> Sequence[UUID]: ...

    async def create_job(
        self,
        tenant_id: UUID,
        job_id: UUID,
        *,
        title: str,
        description: str | None,
        department_id: UUID,
        position_id: UUID,
        location_id: UUID,
        openings: int,
        created_by: UUID,
    ) -> Job: ...

    async def get_job(self, tenant_id: UUID, job_id: UUID) -> Job | None: ...

    async def lock_job(self, tenant_id: UUID, job_id: UUID) -> Job | None: ...

    async def list_jobs(
        self, tenant_id: UUID, filters: JobFilters, page: PageParams
    ) -> tuple[Sequence[Job], int]: ...

    async def update_job(
        self,
        tenant_id: UUID,
        job_id: UUID,
        *,
        now: datetime,
        **changes: Any,
    ) -> Job | None: ...

    async def transition_open(
        self, tenant_id: UUID, job_id: UUID, *, now: datetime
    ) -> Job | None: ...

    async def transition_close(
        self, tenant_id: UUID, job_id: UUID, *, now: datetime
    ) -> Job | None: ...

    async def visible_candidate_ids(
        self, tenant_id: UUID, employee_id: UUID
    ) -> Sequence[UUID]: ...

    async def create_candidate(
        self,
        tenant_id: UUID,
        candidate_id: UUID,
        *,
        job_id: UUID,
        first_name: str,
        last_name: str,
        email: str,
        phone: str | None,
        source: CandidateSource,
        notes: str | None,
    ) -> Candidate: ...

    async def get_candidate(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> Candidate | None: ...

    async def lock_candidate(
        self, tenant_id: UUID, candidate_id: UUID
    ) -> Candidate | None: ...

    async def list_candidates(
        self, tenant_id: UUID, filters: CandidateFilters, page: PageParams
    ) -> tuple[Sequence[Candidate], int]: ...

    async def update_candidate(
        self,
        tenant_id: UUID,
        candidate_id: UUID,
        *,
        now: datetime,
        **changes: Any,
    ) -> Candidate | None: ...

    async def transition_candidate(
        self,
        tenant_id: UUID,
        candidate_id: UUID,
        *,
        from_status: CandidateStatus,
        to_status: CandidateStatus,
        now: datetime,
        stage_note: str | None = None,
        rejected_from: CandidateRejectedFrom | None = None,
    ) -> Candidate | None: ...

    async def count_hired(self, tenant_id: UUID, job_id: UUID) -> int: ...

    async def mark_hired(
        self,
        tenant_id: UUID,
        candidate_id: UUID,
        *,
        employee_id: UUID,
        hired_at: datetime,
        now: datetime,
    ) -> Candidate | None: ...

    async def interviewer_facts(
        self, tenant_id: UUID, employee_id: UUID
    ) -> InterviewerFacts | None: ...

    async def create_interview(
        self,
        tenant_id: UUID,
        interview_id: UUID,
        *,
        candidate_id: UUID,
        job_id: UUID,
        interviewer_id: UUID,
        scheduled_at: datetime,
        notes: str | None,
    ) -> Interview: ...

    async def get_interview(
        self, tenant_id: UUID, interview_id: UUID
    ) -> Interview | None: ...

    async def list_interviews(
        self, tenant_id: UUID, filters: InterviewFilters, page: PageParams
    ) -> tuple[Sequence[Interview], int]: ...

    async def list_candidate_interviews(
        self,
        tenant_id: UUID,
        candidate_id: UUID,
        *,
        interviewer_id: UUID | None = None,
    ) -> Sequence[Interview]: ...

    async def update_interview(
        self,
        tenant_id: UUID,
        interview_id: UUID,
        *,
        now: datetime,
        **changes: Any,
    ) -> Interview | None: ...

    async def complete_interview(
        self,
        tenant_id: UUID,
        interview_id: UUID,
        *,
        interviewer_id: UUID,
        rating: int,
        feedback_notes: str | None,
        now: datetime,
    ) -> Interview | None: ...

    async def cancel_interview(
        self,
        tenant_id: UUID,
        interview_id: UUID,
        *,
        note: str | None,
        now: datetime,
    ) -> Interview | None: ...
