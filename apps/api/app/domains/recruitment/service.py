from collections.abc import Sequence
from datetime import date, datetime
from enum import StrEnum
from typing import Any, Protocol, cast
from uuid import UUID

from uuid_utils.compat import uuid7

from app.domains.recruitment import events
from app.domains.recruitment.exceptions import (
    CandidateNotFoundError,
    CandidateNotOpenError,
    CandidateStageConflictError,
    HireDateInFutureError,
    InterviewerNotActiveError,
    InterviewerNotFoundError,
    InterviewNotFoundError,
    InterviewNotScheduledError,
    JobNotDraftError,
    JobNotFoundError,
    JobNotOpenError,
    JobOpeningsFilledError,
    RecruitmentDeniedError,
)
from app.domains.recruitment.policies import (
    ensure_can_manage,
    ensure_has_standing,
    is_management,
)
from app.domains.recruitment.repository import (
    CandidateFilters,
    EmployeeHirePayload,
    EmployeeHirePort,
    InterviewFilters,
    JobFilters,
    RecruitmentRepository,
)
from app.domains.recruitment.schemas import (
    Candidate,
    CandidateCreate,
    CandidateDecision,
    CandidateDetail,
    CandidateListPage,
    CandidateRejectedFrom,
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
from app.shared.audit import AuditEntryCreate, AuditWriter
from app.shared.identity import Identity
from app.shared.outbox import EventOutbox
from app.shared.pagination import PageParams

PII_CHANGED = "changed"
_CANDIDATE_OPEN = (
    CandidateStatus.APPLIED,
    CandidateStatus.INTERVIEWING,
    CandidateStatus.OFFERED,
)
_CANDIDATE_PII_FIELDS = frozenset(
    {"first_name", "last_name", "email", "phone", "notes"}
)


class OrgReferenceReader(Protocol):
    async def get(self, identity: Identity, reference_id: UUID, /) -> object: ...


def _value(value: object) -> object:
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, StrEnum):
        return value.value
    return value


class RecruitmentService:
    def __init__(
        self,
        repo: RecruitmentRepository,
        audit: AuditWriter,
        outbox: EventOutbox,
        departments: OrgReferenceReader,
        positions: OrgReferenceReader,
        locations: OrgReferenceReader,
        hire: EmployeeHirePort,
    ) -> None:
        self._repo = repo
        self._audit = audit
        self._outbox = outbox
        self._departments = departments
        self._positions = positions
        self._locations = locations
        self._hire = hire

    async def create_job(
        self, identity: Identity, payload: JobCreate, now: datetime
    ) -> Job:
        ensure_can_manage(identity)
        await self._ensure_org_refs(
            identity,
            payload.department_id,
            payload.position_id,
            payload.location_id,
        )

        job = await self._repo.create_job(
            identity.tenant_id,
            uuid7(),
            title=payload.title,
            description=payload.description,
            department_id=payload.department_id,
            position_id=payload.position_id,
            location_id=payload.location_id,
            openings=payload.openings,
            created_by=identity.actor_id,
        )

        changes: dict[str, Any] = {
            "title": {"old": None, "new": job.title},
            "department_id": {"old": None, "new": str(job.department_id)},
            "position_id": {"old": None, "new": str(job.position_id)},
            "location_id": {"old": None, "new": str(job.location_id)},
            "openings": {"old": None, "new": job.openings},
            "status": {"old": None, "new": job.status.value},
        }
        if job.description is not None:
            changes["description"] = {"old": None, "new": job.description}
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="job.created",
                entity_type="job",
                entity_id=job.id,
                occurred_at=now,
                changes=changes,
            )
        )
        return job

    async def update_job(
        self,
        identity: Identity,
        job_id: UUID,
        payload: JobUpdate,
        now: datetime,
    ) -> Job:
        ensure_can_manage(identity)
        existing = await self._get_manageable(identity, job_id)
        if existing.status is JobStatus.CLOSED:
            raise JobNotOpenError()

        changes = payload.model_dump(exclude_unset=True)
        if not changes:
            return existing

        if "department_id" in changes:
            await self._departments.get(identity, changes["department_id"])
        if "position_id" in changes:
            await self._positions.get(identity, changes["position_id"])
        if "location_id" in changes:
            await self._locations.get(identity, changes["location_id"])

        updated = await self._repo.update_job(
            identity.tenant_id, job_id, now=now, **changes
        )
        if updated is None:
            raise JobNotOpenError()

        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="job.updated",
                entity_type="job",
                entity_id=job_id,
                occurred_at=now,
                changes={
                    field: {
                        "old": _value(getattr(existing, field)),
                        "new": _value(getattr(updated, field)),
                    }
                    for field in changes
                },
            )
        )
        return updated

    async def open_job(self, identity: Identity, job_id: UUID, now: datetime) -> Job:
        ensure_can_manage(identity)
        existing = await self._get_manageable(identity, job_id)
        if existing.status is not JobStatus.DRAFT:
            raise JobNotDraftError()

        updated = await self._repo.transition_open(identity.tenant_id, job_id, now=now)
        if updated is None:
            raise JobNotDraftError()

        await self._outbox.append(
            events.job_opened(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                job_id=updated.id,
                position_id=updated.position_id,
                department_id=updated.department_id,
                location_id=updated.location_id,
                openings=updated.openings,
            )
        )
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="job.opened",
                entity_type="job",
                entity_id=updated.id,
                occurred_at=now,
                changes={
                    "status": {
                        "old": JobStatus.DRAFT.value,
                        "new": JobStatus.OPEN.value,
                    }
                },
            )
        )
        return updated

    async def close_job(self, identity: Identity, job_id: UUID, now: datetime) -> Job:
        ensure_can_manage(identity)
        existing = await self._get_manageable(identity, job_id)
        if existing.status is not JobStatus.OPEN:
            raise JobNotOpenError()

        updated = await self._repo.transition_close(identity.tenant_id, job_id, now=now)
        if updated is None:
            raise JobNotOpenError()

        await self._outbox.append(
            events.job_closed(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                job_id=updated.id,
                closed_by=identity.actor_id,
            )
        )
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="job.closed",
                entity_type="job",
                entity_id=updated.id,
                occurred_at=now,
                changes={
                    "status": {
                        "old": JobStatus.OPEN.value,
                        "new": JobStatus.CLOSED.value,
                    }
                },
            )
        )
        return updated

    async def create_candidate(
        self,
        identity: Identity,
        job_id: UUID,
        payload: CandidateCreate,
        now: datetime,
    ) -> Candidate:
        ensure_can_manage(identity)
        job = await self._repo.get_job(identity.tenant_id, job_id)
        if job is None:
            raise JobNotFoundError()
        if job.status is not JobStatus.OPEN:
            raise JobNotOpenError()

        candidate = await self._repo.create_candidate(
            identity.tenant_id,
            uuid7(),
            job_id=job_id,
            first_name=payload.first_name,
            last_name=payload.last_name,
            email=payload.email,
            phone=payload.phone,
            source=payload.source,
            notes=payload.notes,
        )

        await self._outbox.append(
            events.candidate_created(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                candidate_id=candidate.id,
                job_id=candidate.job_id,
                source=cast("events.CandidateSource", candidate.source.value),
            )
        )
        changes: dict[str, Any] = {
            "job_id": {"old": None, "new": str(candidate.job_id)},
            "source": {"old": None, "new": candidate.source.value},
            "status": {"old": None, "new": candidate.status.value},
            "first_name": PII_CHANGED,
            "last_name": PII_CHANGED,
            "email": PII_CHANGED,
        }
        if candidate.phone is not None:
            changes["phone"] = PII_CHANGED
        if candidate.notes is not None:
            changes["notes"] = PII_CHANGED
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="candidate.created",
                entity_type="candidate",
                entity_id=candidate.id,
                occurred_at=now,
                changes=changes,
            )
        )
        return candidate

    async def update_candidate(
        self,
        identity: Identity,
        candidate_id: UUID,
        payload: CandidateUpdate,
        now: datetime,
    ) -> Candidate:
        ensure_can_manage(identity)
        existing = await self._manageable_candidate(identity, candidate_id)

        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return existing

        updated = await self._repo.update_candidate(
            identity.tenant_id, candidate_id, now=now, **updates
        )
        if updated is None:
            raise CandidateNotFoundError()

        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="candidate.updated",
                entity_type="candidate",
                entity_id=candidate_id,
                occurred_at=now,
                changes={
                    field: (
                        PII_CHANGED
                        if field in _CANDIDATE_PII_FIELDS
                        else {
                            "old": _value(getattr(existing, field)),
                            "new": _value(getattr(updated, field)),
                        }
                    )
                    for field in updates
                },
            )
        )
        return updated

    async def advance_candidate(
        self, identity: Identity, candidate_id: UUID, now: datetime
    ) -> Candidate:
        ensure_can_manage(identity)
        existing = await self._manageable_candidate(identity, candidate_id)
        match existing.status:
            case CandidateStatus.APPLIED:
                to_status = CandidateStatus.INTERVIEWING
            case CandidateStatus.INTERVIEWING:
                to_status = CandidateStatus.OFFERED
            case _:
                raise CandidateStageConflictError()

        updated = await self._repo.transition_candidate(
            identity.tenant_id,
            candidate_id,
            from_status=existing.status,
            to_status=to_status,
            now=now,
        )
        if updated is None:
            raise CandidateStageConflictError()

        await self._outbox.append(
            events.candidate_advanced(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                candidate_id=updated.id,
                job_id=updated.job_id,
                from_stage=cast("events.CandidateStage", existing.status.value),
                to_stage=cast("events.CandidateStage", to_status.value),
            )
        )
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="candidate.advanced",
                entity_type="candidate",
                entity_id=updated.id,
                occurred_at=now,
                changes={
                    "status": {
                        "old": existing.status.value,
                        "new": to_status.value,
                    }
                },
            )
        )
        return updated

    async def reject_candidate(
        self,
        identity: Identity,
        candidate_id: UUID,
        payload: CandidateDecision,
        now: datetime,
    ) -> Candidate:
        ensure_can_manage(identity)
        existing = await self._manageable_candidate(identity, candidate_id)
        if existing.status not in _CANDIDATE_OPEN:
            raise CandidateNotOpenError()
        rejected_from = CandidateRejectedFrom(existing.status.value)

        updated = await self._repo.transition_candidate(
            identity.tenant_id,
            candidate_id,
            from_status=existing.status,
            to_status=CandidateStatus.REJECTED,
            now=now,
            stage_note=payload.note,
            rejected_from=rejected_from,
        )
        if updated is None:
            raise CandidateNotOpenError()

        await self._outbox.append(
            events.candidate_rejected(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                candidate_id=updated.id,
                job_id=updated.job_id,
                rejected_from=cast("events.CandidateStage", rejected_from.value),
                rejected_by=identity.actor_id,
            )
        )
        changes: dict[str, Any] = {
            "status": {
                "old": existing.status.value,
                "new": CandidateStatus.REJECTED.value,
            },
            "rejected_from": {"old": None, "new": rejected_from.value},
        }
        if payload.note is not None:
            changes["stage_note"] = PII_CHANGED
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="candidate.rejected",
                entity_type="candidate",
                entity_id=updated.id,
                occurred_at=now,
                changes=changes,
            )
        )
        return updated

    async def withdraw_candidate(
        self,
        identity: Identity,
        candidate_id: UUID,
        payload: CandidateDecision,
        now: datetime,
    ) -> Candidate:
        ensure_can_manage(identity)
        existing = await self._manageable_candidate(identity, candidate_id)
        if existing.status not in _CANDIDATE_OPEN:
            raise CandidateNotOpenError()

        updated = await self._repo.transition_candidate(
            identity.tenant_id,
            candidate_id,
            from_status=existing.status,
            to_status=CandidateStatus.WITHDRAWN,
            now=now,
            stage_note=payload.note,
        )
        if updated is None:
            raise CandidateNotOpenError()

        await self._outbox.append(
            events.candidate_withdrawn(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                candidate_id=updated.id,
                job_id=updated.job_id,
                withdrawn_from=cast("events.CandidateStage", existing.status.value),
            )
        )
        changes: dict[str, Any] = {
            "status": {
                "old": existing.status.value,
                "new": CandidateStatus.WITHDRAWN.value,
            }
        }
        if payload.note is not None:
            changes["stage_note"] = PII_CHANGED
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="candidate.withdrawn",
                entity_type="candidate",
                entity_id=updated.id,
                occurred_at=now,
                changes=changes,
            )
        )
        return updated

    async def hire_candidate(
        self,
        identity: Identity,
        candidate_id: UUID,
        payload: HireCandidate,
        now: datetime,
    ) -> CandidateDetail:
        ensure_can_manage(identity)

        candidate = await self._repo.lock_candidate(identity.tenant_id, candidate_id)
        if candidate is None:
            raise CandidateNotFoundError()
        if candidate.status is not CandidateStatus.OFFERED:
            raise CandidateStageConflictError()

        job = await self._repo.lock_job(identity.tenant_id, candidate.job_id)
        if job is None:  # pragma: no cover — the candidate FK guarantees the job
            raise JobNotFoundError()
        if job.status is not JobStatus.OPEN:
            raise JobNotOpenError()
        hired = await self._repo.count_hired(identity.tenant_id, job.id)
        if hired >= job.openings:
            raise JobOpeningsFilledError()
        if payload.hired_at > now.date():
            raise HireDateInFutureError()

        employee_id = await self._hire.create_employee(
            identity.tenant_id,
            identity.actor_id,
            self._hire_payload(candidate, job, payload),
            now,
        )

        updated = await self._repo.mark_hired(
            identity.tenant_id,
            candidate_id,
            employee_id=employee_id,
            hired_at=now,
            now=now,
        )
        if updated is None:  # pragma: no cover — the FOR UPDATE lock prevents it
            raise CandidateStageConflictError()

        await self._outbox.append(
            events.candidate_hired(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                candidate_id=updated.id,
                job_id=updated.job_id,
                employee_id=employee_id,
                hired_by=identity.actor_id,
            )
        )
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="candidate.hired",
                entity_type="candidate",
                entity_id=updated.id,
                occurred_at=now,
                changes={
                    "status": {
                        "old": CandidateStatus.OFFERED.value,
                        "new": CandidateStatus.HIRED.value,
                    },
                    "employee_id": {"old": None, "new": str(employee_id)},
                    "hired_at": {"old": None, "new": now.isoformat()},
                },
            )
        )
        return self._detail(
            updated,
            await self._repo.list_candidate_interviews(identity.tenant_id, updated.id),
        )

    async def list_jobs(
        self,
        identity: Identity,
        *,
        status: JobStatus | None,
        q: str | None,
        department_id: UUID | None,
        page: PageParams,
    ) -> JobListPage:
        scope = await self._read_scope(identity)
        filters = JobFilters(
            status=status,
            q=q,
            department_id=department_id,
            visible_job_ids=scope,
        )
        items, total = await self._repo.list_jobs(identity.tenant_id, filters, page)
        return JobListPage(items=list(items), page=page.make_page(total))

    async def get_job(self, identity: Identity, job_id: UUID) -> Job:
        job = await self._repo.get_job(identity.tenant_id, job_id)
        if job is None:
            raise JobNotFoundError()
        scope = await self._read_scope(identity)
        if scope is not None and job.id not in scope:
            raise JobNotFoundError()
        return job

    async def list_candidates(
        self,
        identity: Identity,
        *,
        job_id: UUID | None,
        status: CandidateStatus | None,
        q: str | None,
        page: PageParams,
    ) -> CandidateListPage:
        scope = await self._candidate_scope(identity)
        if job_id is not None:
            job = await self._repo.get_job(identity.tenant_id, job_id)
            if job is None:
                raise JobNotFoundError()
        filters = CandidateFilters(
            job_id=job_id,
            status=status,
            q=q,
            visible_candidate_ids=scope,
        )
        items, total = await self._repo.list_candidates(
            identity.tenant_id, filters, page
        )
        return CandidateListPage(items=list(items), page=page.make_page(total))

    async def get_candidate(
        self, identity: Identity, candidate_id: UUID
    ) -> CandidateDetail:
        scope = await self._candidate_scope(identity)
        candidate = await self._repo.get_candidate(identity.tenant_id, candidate_id)
        if candidate is None:
            raise CandidateNotFoundError()
        if scope is not None and candidate.id not in scope:
            raise CandidateNotFoundError()
        interviewer_id: UUID | None = None
        if not is_management(identity):
            if identity.employee_id is None:
                raise CandidateNotFoundError()
            interviewer_id = identity.employee_id
        interviews = await self._repo.list_candidate_interviews(
            identity.tenant_id, candidate.id, interviewer_id=interviewer_id
        )
        return self._detail(candidate, interviews)

    async def list_interviews(
        self,
        identity: Identity,
        *,
        candidate_id: UUID | None,
        job_id: UUID | None,
        status: InterviewStatus | None,
        mine: bool,
        interviewer_id: UUID | None,
        scheduled_from: date | None,
        scheduled_to: date | None,
        page: PageParams,
    ) -> InterviewListPage:
        ensure_has_standing(identity)
        management = is_management(identity)

        if not management and interviewer_id is not None:
            raise RecruitmentDeniedError()

        if candidate_id is not None:
            candidate = await self._repo.get_candidate(identity.tenant_id, candidate_id)
            if candidate is None:
                raise CandidateNotFoundError()
            if not management:
                scope = await self._candidate_scope(identity)
                if scope is not None and candidate.id not in scope:
                    raise CandidateNotFoundError()

        if job_id is not None:
            job = await self._repo.get_job(identity.tenant_id, job_id)
            if job is None:
                raise JobNotFoundError()
            if not management:
                scope = await self._read_scope(identity)
                if scope is not None and job.id not in scope:
                    raise JobNotFoundError()

        effective_interviewer: UUID | None = None
        empty_scope = False
        if management:
            if mine:
                effective_interviewer = identity.employee_id
                empty_scope = identity.employee_id is None
            else:
                effective_interviewer = interviewer_id
                if interviewer_id is not None:
                    facts = await self._repo.interviewer_facts(
                        identity.tenant_id, interviewer_id
                    )
                    if facts is None:
                        raise InterviewerNotFoundError()
        elif identity.employee_id is None:
            empty_scope = True
        else:
            effective_interviewer = identity.employee_id

        if empty_scope:
            return InterviewListPage(items=[], page=page.make_page(0))

        items, total = await self._repo.list_interviews(
            identity.tenant_id,
            InterviewFilters(
                candidate_id=candidate_id,
                job_id=job_id,
                status=status,
                interviewer_id=effective_interviewer,
                scheduled_from=scheduled_from,
                scheduled_to=scheduled_to,
            ),
            page,
        )
        return InterviewListPage(items=list(items), page=page.make_page(total))

    async def schedule_interview(
        self,
        identity: Identity,
        candidate_id: UUID,
        payload: InterviewSchedule,
        now: datetime,
    ) -> Interview:
        ensure_can_manage(identity)
        candidate = await self._repo.lock_candidate(identity.tenant_id, candidate_id)
        if candidate is None:
            raise CandidateNotFoundError()
        if candidate.status is not CandidateStatus.INTERVIEWING:
            raise CandidateStageConflictError()
        await self._ensure_active_interviewer(
            identity.tenant_id, payload.interviewer_id
        )

        interview = await self._repo.create_interview(
            identity.tenant_id,
            uuid7(),
            candidate_id=candidate.id,
            job_id=candidate.job_id,
            interviewer_id=payload.interviewer_id,
            scheduled_at=payload.scheduled_at,
            notes=payload.notes,
        )

        await self._outbox.append(
            events.interview_scheduled(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                interview_id=interview.id,
                candidate_id=interview.candidate_id,
                job_id=interview.job_id,
                interviewer_id=interview.interviewer_id,
            )
        )
        changes: dict[str, Any] = {
            "candidate_id": {"old": None, "new": str(interview.candidate_id)},
            "job_id": {"old": None, "new": str(interview.job_id)},
            "interviewer_id": {"old": None, "new": str(interview.interviewer_id)},
            "scheduled_at": {"old": None, "new": interview.scheduled_at.isoformat()},
            "status": {"old": None, "new": InterviewStatus.SCHEDULED.value},
        }
        if interview.notes is not None:
            changes["notes"] = PII_CHANGED
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="interview.scheduled",
                entity_type="interview",
                entity_id=interview.id,
                occurred_at=now,
                changes=changes,
            )
        )
        return interview

    async def update_interview(
        self,
        identity: Identity,
        interview_id: UUID,
        payload: InterviewUpdate,
        now: datetime,
    ) -> Interview:
        ensure_can_manage(identity)
        existing = await self._repo.get_interview(identity.tenant_id, interview_id)
        if existing is None:
            raise InterviewNotFoundError()
        if existing.status is not InterviewStatus.SCHEDULED:
            raise InterviewNotScheduledError()

        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return existing
        if "interviewer_id" in updates:
            await self._ensure_active_interviewer(
                identity.tenant_id, updates["interviewer_id"]
            )

        updated = await self._repo.update_interview(
            identity.tenant_id, interview_id, now=now, **updates
        )
        if updated is None:
            raise InterviewNotScheduledError()

        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="interview.updated",
                entity_type="interview",
                entity_id=interview_id,
                occurred_at=now,
                changes={
                    field: (
                        PII_CHANGED
                        if field in {"notes", "feedback_notes"}
                        else {
                            "old": _value(getattr(existing, field)),
                            "new": _value(getattr(updated, field)),
                        }
                    )
                    for field in updates
                },
            )
        )
        return updated

    async def complete_interview(
        self,
        identity: Identity,
        interview_id: UUID,
        payload: InterviewFeedback,
        now: datetime,
    ) -> Interview:
        ensure_has_standing(identity)
        existing = await self._repo.get_interview(identity.tenant_id, interview_id)
        if existing is None:
            raise InterviewNotFoundError()
        interviewer_id = identity.employee_id
        if interviewer_id is None or interviewer_id != existing.interviewer_id:
            if is_management(identity):
                raise RecruitmentDeniedError()
            raise InterviewNotFoundError()
        if existing.status is not InterviewStatus.SCHEDULED:
            raise InterviewNotScheduledError()

        updated = await self._repo.complete_interview(
            identity.tenant_id,
            interview_id,
            interviewer_id=interviewer_id,
            rating=payload.rating,
            feedback_notes=payload.notes,
            now=now,
        )
        if updated is None:
            latest = await self._repo.get_interview(identity.tenant_id, interview_id)
            if latest is None:
                raise InterviewNotFoundError()
            if latest.interviewer_id != interviewer_id:
                if is_management(identity):
                    raise RecruitmentDeniedError()
                raise InterviewNotFoundError()
            raise InterviewNotScheduledError()

        await self._outbox.append(
            events.interview_completed(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                interview_id=updated.id,
                candidate_id=updated.candidate_id,
                job_id=updated.job_id,
                interviewer_id=updated.interviewer_id,
                completed_by=identity.actor_id,
            )
        )
        changes: dict[str, Any] = {
            "status": {
                "old": InterviewStatus.SCHEDULED.value,
                "new": InterviewStatus.COMPLETED.value,
            },
            "rating": {"old": None, "new": payload.rating},
            "completed_at": {"old": None, "new": now.isoformat()},
        }
        if payload.notes is not None:
            changes["feedback_notes"] = PII_CHANGED
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="interview.completed",
                entity_type="interview",
                entity_id=updated.id,
                occurred_at=now,
                changes=changes,
            )
        )
        return updated

    async def cancel_interview(
        self,
        identity: Identity,
        interview_id: UUID,
        payload: CandidateDecision,
        now: datetime,
    ) -> Interview:
        ensure_can_manage(identity)
        existing = await self._repo.get_interview(identity.tenant_id, interview_id)
        if existing is None:
            raise InterviewNotFoundError()
        if existing.status is not InterviewStatus.SCHEDULED:
            raise InterviewNotScheduledError()

        updated = await self._repo.cancel_interview(
            identity.tenant_id, interview_id, note=payload.note, now=now
        )
        if updated is None:
            raise InterviewNotScheduledError()

        await self._outbox.append(
            events.interview_cancelled(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                interview_id=updated.id,
                candidate_id=updated.candidate_id,
                job_id=updated.job_id,
                cancelled_by=identity.actor_id,
            )
        )
        changes: dict[str, Any] = {
            "status": {
                "old": InterviewStatus.SCHEDULED.value,
                "new": InterviewStatus.CANCELLED.value,
            },
            "cancelled_at": {"old": None, "new": now.isoformat()},
        }
        if payload.note is not None:
            changes["notes"] = PII_CHANGED
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action="interview.cancelled",
                entity_type="interview",
                entity_id=updated.id,
                occurred_at=now,
                changes=changes,
            )
        )
        return updated

    async def _get_manageable(self, identity: Identity, job_id: UUID) -> Job:
        job = await self._repo.get_job(identity.tenant_id, job_id)
        if job is None:
            raise JobNotFoundError()
        return job

    async def _manageable_candidate(
        self, identity: Identity, candidate_id: UUID
    ) -> Candidate:
        candidate = await self._repo.get_candidate(identity.tenant_id, candidate_id)
        if candidate is None:
            raise CandidateNotFoundError()
        return candidate

    async def _candidate_scope(self, identity: Identity) -> Sequence[UUID] | None:
        ensure_has_standing(identity)
        if is_management(identity):
            return None
        if identity.employee_id is None:
            return []
        return await self._repo.visible_candidate_ids(
            identity.tenant_id, identity.employee_id
        )

    async def _read_scope(self, identity: Identity) -> Sequence[UUID] | None:
        ensure_has_standing(identity)
        if is_management(identity):
            return None
        if identity.employee_id is None:
            return []
        return await self._repo.visible_job_ids(
            identity.tenant_id, identity.employee_id
        )

    async def _ensure_org_refs(
        self,
        identity: Identity,
        department_id: UUID,
        position_id: UUID,
        location_id: UUID,
    ) -> None:
        await self._departments.get(identity, department_id)
        await self._positions.get(identity, position_id)
        await self._locations.get(identity, location_id)

    async def _ensure_active_interviewer(
        self, tenant_id: UUID, interviewer_id: UUID
    ) -> None:
        facts = await self._repo.interviewer_facts(tenant_id, interviewer_id)
        if facts is None:
            raise InterviewerNotFoundError()
        if not facts.active:
            raise InterviewerNotActiveError()

    @staticmethod
    def _detail(
        candidate: Candidate, interviews: Sequence[Interview]
    ) -> CandidateDetail:
        return CandidateDetail(**candidate.model_dump(), interviews=list(interviews))

    @staticmethod
    def _hire_payload(
        candidate: Candidate, job: Job, payload: HireCandidate
    ) -> EmployeeHirePayload:
        return EmployeeHirePayload(
            first_name=(
                candidate.first_name
                if payload.first_name is None
                else payload.first_name
            ),
            last_name=(
                candidate.last_name if payload.last_name is None else payload.last_name
            ),
            email=candidate.email if payload.email is None else payload.email,
            phone=candidate.phone if payload.phone is None else payload.phone,
            department_id=job.department_id,
            position_id=job.position_id,
            location_id=job.location_id,
            manager_id=payload.manager_id,
            employment_type=payload.employment_type.value,
            hired_at=payload.hired_at,
            employee_code=payload.employee_code,
        )
