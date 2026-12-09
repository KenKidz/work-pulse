from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Protocol
from uuid import UUID

from pydantic import BaseModel

from app.domains.performance.schemas import (
    EmployeeSkill,
    Goal,
    GoalStatus,
    Review,
    ReviewFeedback,
    ReviewStatus,
    Skill,
)
from app.shared.pagination import PageParams


@dataclass(frozen=True, slots=True)
class EmployeeFacts:
    id: UUID
    active: bool
    manager_id: UUID | None


@dataclass(frozen=True, slots=True)
class ReviewRecord:
    review: Review
    author_id: UUID


@dataclass(frozen=True, slots=True)
class SkillArchiveResult:
    skill: Skill
    changed: bool


class EmployeeScope(Protocol):
    async def visible_employee_ids(
        self, tenant_id: UUID, manager_employee_id: UUID | None
    ) -> Sequence[UUID]: ...


class GoalFilters(BaseModel):
    employee_id: UUID | None = None
    status: GoalStatus | None = None
    visible_employee_ids: Sequence[UUID] | None = None


class ReviewFilters(BaseModel):
    employee_id: UUID | None = None
    status: ReviewStatus | None = None
    visible_employee_ids: Sequence[UUID] | None = None
    completed_only_employee_ids: Sequence[UUID] | None = None
    hidden_non_completed_employee_ids: Sequence[UUID] | None = None
    author_id: UUID | None = None
    feedback_provider_id: UUID | None = None


class SkillFilters(BaseModel):
    q: str | None = None
    include_archived: bool = False


class PerformanceRepository(Protocol):
    async def employee_facts(
        self, tenant_id: UUID, employee_id: UUID
    ) -> EmployeeFacts | None: ...

    async def employee_facts_many(
        self, tenant_id: UUID, employee_ids: Sequence[UUID]
    ) -> dict[UUID, EmployeeFacts]: ...

    async def user_employee_id(self, tenant_id: UUID, user_id: UUID) -> UUID | None: ...

    async def create_goal(
        self,
        tenant_id: UUID,
        goal_id: UUID,
        *,
        employee_id: UUID,
        title: str,
        description: str | None,
        due_date: date | None,
        progress_pct: int,
    ) -> Goal: ...

    async def get_goal(self, tenant_id: UUID, goal_id: UUID) -> Goal | None: ...

    async def list_goals(
        self, tenant_id: UUID, filters: GoalFilters, page: PageParams
    ) -> tuple[Sequence[Goal], int]: ...

    async def update_goal(
        self,
        tenant_id: UUID,
        goal_id: UUID,
        *,
        now: datetime,
        **changes: Any,
    ) -> Goal | None: ...

    async def transition_goal_activate(
        self, tenant_id: UUID, goal_id: UUID, *, now: datetime
    ) -> Goal | None: ...

    async def transition_goal_complete(
        self, tenant_id: UUID, goal_id: UUID, *, now: datetime
    ) -> Goal | None: ...

    async def transition_goal_cancel(
        self,
        tenant_id: UUID,
        goal_id: UUID,
        *,
        from_status: GoalStatus,
        now: datetime,
    ) -> Goal | None: ...

    async def create_review(
        self,
        tenant_id: UUID,
        review_id: UUID,
        *,
        employee_id: UUID,
        author_id: UUID,
        period: str | None,
        rating: int | None,
        strengths: str | None,
        improvements: str | None,
        feedback_provider_ids: Sequence[UUID],
    ) -> Review: ...

    async def get_review(self, tenant_id: UUID, review_id: UUID) -> Review | None: ...

    async def get_review_with_author(
        self, tenant_id: UUID, review_id: UUID
    ) -> ReviewRecord | None: ...

    async def list_reviews(
        self, tenant_id: UUID, filters: ReviewFilters, page: PageParams
    ) -> tuple[Sequence[Review], int]: ...

    async def update_review(
        self,
        tenant_id: UUID,
        review_id: UUID,
        *,
        now: datetime,
        **changes: Any,
    ) -> Review | None: ...

    async def replace_review_providers(
        self,
        tenant_id: UUID,
        review_id: UUID,
        *,
        employee_ids: Sequence[UUID],
        now: datetime,
    ) -> bool: ...

    async def feedback_author_ids(
        self, tenant_id: UUID, review_id: UUID
    ) -> Sequence[UUID]: ...

    async def transition_review_complete(
        self, tenant_id: UUID, review_id: UUID, *, now: datetime
    ) -> Review | None: ...

    async def transition_review_cancel(
        self, tenant_id: UUID, review_id: UUID, *, now: datetime
    ) -> Review | None: ...

    async def create_feedback(
        self,
        tenant_id: UUID,
        feedback_id: UUID,
        *,
        review_id: UUID,
        author_id: UUID,
        comment: str,
        now: datetime,
    ) -> ReviewFeedback | None: ...

    async def list_feedback(
        self,
        tenant_id: UUID,
        review_id: UUID,
        *,
        author_id: UUID | None = None,
    ) -> Sequence[ReviewFeedback]: ...

    async def skill_name_taken(
        self, tenant_id: UUID, name: str, *, exclude_id: UUID | None = None
    ) -> bool: ...

    async def create_skill(
        self,
        tenant_id: UUID,
        skill_id: UUID,
        *,
        name: str,
        description: str | None,
    ) -> Skill: ...

    async def get_skill(self, tenant_id: UUID, skill_id: UUID) -> Skill | None: ...

    async def list_skills(
        self, tenant_id: UUID, filters: SkillFilters, page: PageParams
    ) -> tuple[Sequence[Skill], int]: ...

    async def update_skill(
        self,
        tenant_id: UUID,
        skill_id: UUID,
        *,
        now: datetime,
        **changes: Any,
    ) -> Skill | None: ...

    async def archive_skill(
        self, tenant_id: UUID, skill_id: UUID, *, now: datetime
    ) -> SkillArchiveResult | None: ...

    async def restore_skill(
        self, tenant_id: UUID, skill_id: UUID, *, now: datetime
    ) -> SkillArchiveResult | None: ...

    async def record_employee_skill(
        self,
        tenant_id: UUID,
        *,
        employee_id: UUID,
        skill_id: UUID,
        proficiency: int,
        note: str | None,
    ) -> EmployeeSkill: ...

    async def list_employee_skills(
        self, tenant_id: UUID, employee_id: UUID
    ) -> Sequence[EmployeeSkill]: ...

    async def get_employee_skill(
        self, tenant_id: UUID, employee_id: UUID, skill_id: UUID
    ) -> EmployeeSkill | None: ...

    async def update_employee_skill(
        self,
        tenant_id: UUID,
        employee_id: UUID,
        skill_id: UUID,
        *,
        proficiency: int,
        note: str | None,
        now: datetime,
    ) -> EmployeeSkill | None: ...

    async def remove_employee_skill(
        self, tenant_id: UUID, employee_id: UUID, skill_id: UUID
    ) -> bool: ...
