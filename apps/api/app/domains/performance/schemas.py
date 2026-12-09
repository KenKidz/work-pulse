from datetime import date, datetime
from enum import StrEnum
from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.shared.pagination import Page


class GoalStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ReviewStatus(StrEnum):
    DRAFT = "draft"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Goal(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    title: str
    description: str | None = None
    due_date: date | None = None
    progress_pct: int
    status: GoalStatus
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None


class GoalCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    employee_id: UUID | None = None
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=1, max_length=2000)
    due_date: date | None = None
    progress_pct: int = Field(default=0, ge=0, le=100)


class GoalUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=1, max_length=2000)
    due_date: date | None = None
    progress_pct: int | None = Field(default=None, ge=0, le=100)

    @model_validator(mode="after")
    def _reject_explicit_null_required(self) -> Self:
        for field in ("title", "progress_pct"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} must not be null")
        return self


class Review(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    period: str | None = None
    rating: int | None = None
    strengths: str | None = None
    improvements: str | None = None
    status: ReviewStatus
    feedback_provider_ids: list[UUID] | None = None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None


class ReviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    employee_id: UUID
    period: str | None = Field(default=None, min_length=1, max_length=50)
    feedback_provider_ids: list[UUID] = Field(default_factory=list, max_length=10)


class ReviewUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    period: str | None = Field(default=None, min_length=1, max_length=50)
    rating: int | None = Field(default=None, ge=1, le=5)
    strengths: str | None = Field(default=None, min_length=1, max_length=2000)
    improvements: str | None = Field(default=None, min_length=1, max_length=2000)
    feedback_provider_ids: list[UUID] | None = Field(default=None, max_length=10)

    @model_validator(mode="after")
    def _reject_explicit_null_providers(self) -> Self:
        if (
            "feedback_provider_ids" in self.model_fields_set
            and self.feedback_provider_ids is None
        ):
            raise ValueError("feedback_provider_ids must not be null")
        return self


class ReviewFeedbackCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comment: str = Field(min_length=1, max_length=2000)


class ReviewFeedback(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    review_id: UUID
    author_id: UUID
    comment: str
    created_at: datetime


class ReviewFeedbackList(BaseModel):
    items: list[ReviewFeedback]


class Skill(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None = None
    archived_at: datetime | None = None


class SkillCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, min_length=1, max_length=500)


class SkillUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, min_length=1, max_length=500)

    @model_validator(mode="after")
    def _reject_explicit_null_name(self) -> Self:
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name must not be null")
        return self


class EmployeeSkill(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    skill_id: UUID
    skill_name: str
    proficiency: int
    note: str | None = None
    created_at: datetime
    updated_at: datetime


class EmployeeSkillCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill_id: UUID
    proficiency: int = Field(ge=1, le=5)
    note: str | None = Field(default=None, min_length=1, max_length=500)


class EmployeeSkillUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proficiency: int = Field(ge=1, le=5)
    note: str | None = Field(default=None, min_length=1, max_length=500)


class EmployeeSkillList(BaseModel):
    items: list[EmployeeSkill]


class GoalListPage(BaseModel):
    items: list[Goal]
    page: Page


class ReviewListPage(BaseModel):
    items: list[Review]
    page: Page


class SkillListPage(BaseModel):
    items: list[Skill]
    page: Page
