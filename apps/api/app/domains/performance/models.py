from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from uuid_utils.compat import uuid7

from app.infrastructure.postgres.base import Base


class Goal(Base):
    __tablename__ = "performance_goals"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'active', 'completed', 'cancelled')",
            name="status_valid",
        ),
        CheckConstraint(
            "progress_pct >= 0 AND progress_pct <= 100",
            name="progress_pct_valid",
        ),
        Index(
            "ix_performance_goals_tenant_employee_status_created",
            "tenant_id",
            "employee_id",
            "status",
            "created_at",
        ),
        Index(
            "ix_performance_goals_tenant_created",
            "tenant_id",
            "created_at",
            "id",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    employee_id: Mapped[UUID] = mapped_column(
        ForeignKey("employees.id"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    progress_pct: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class Review(Base):
    __tablename__ = "performance_reviews"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'completed', 'cancelled')",
            name="status_valid",
        ),
        CheckConstraint(
            "rating IS NULL OR (rating >= 1 AND rating <= 5)",
            name="rating_valid",
        ),
        Index(
            "ix_performance_reviews_tenant_employee_status_created",
            "tenant_id",
            "employee_id",
            "status",
            "created_at",
        ),
        Index(
            "ix_performance_reviews_tenant_author_status_created",
            "tenant_id",
            "author_id",
            "status",
            "created_at",
        ),
        Index(
            "ix_performance_reviews_tenant_created",
            "tenant_id",
            "created_at",
            "id",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    employee_id: Mapped[UUID] = mapped_column(
        ForeignKey("employees.id"), nullable=False
    )
    author_id: Mapped[UUID] = mapped_column(nullable=False)
    period: Mapped[str | None] = mapped_column(String(50), nullable=True)
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    strengths: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    improvements: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class ReviewProvider(Base):
    __tablename__ = "performance_review_providers"
    __table_args__ = (
        Index(
            "ix_performance_review_providers_tenant_employee",
            "tenant_id",
            "employee_id",
            "review_id",
        ),
    )

    review_id: Mapped[UUID] = mapped_column(
        ForeignKey("performance_reviews.id"), primary_key=True
    )
    employee_id: Mapped[UUID] = mapped_column(
        ForeignKey("employees.id"), primary_key=True
    )
    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ReviewFeedback(Base):
    __tablename__ = "performance_review_feedback"
    __table_args__ = (
        UniqueConstraint(
            "review_id",
            "author_id",
            name="uq_performance_review_feedback_review_author",
        ),
        Index(
            "ix_performance_review_feedback_tenant_review_created",
            "tenant_id",
            "review_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    review_id: Mapped[UUID] = mapped_column(
        ForeignKey("performance_reviews.id"), nullable=False
    )
    author_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id"), nullable=False)
    comment: Mapped[str] = mapped_column(String(2000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Skill(Base):
    __tablename__ = "performance_skills"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "name",
            name="uq_performance_skills_tenant_name",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class EmployeeSkill(Base):
    __tablename__ = "performance_employee_skills"
    __table_args__ = (
        CheckConstraint(
            "proficiency >= 1 AND proficiency <= 5",
            name="proficiency_valid",
        ),
        Index(
            "ix_performance_employee_skills_tenant_employee",
            "tenant_id",
            "employee_id",
        ),
    )

    employee_id: Mapped[UUID] = mapped_column(
        ForeignKey("employees.id"), primary_key=True
    )
    skill_id: Mapped[UUID] = mapped_column(
        ForeignKey("performance_skills.id"), primary_key=True
    )
    tenant_id: Mapped[UUID] = mapped_column(nullable=False)
    proficiency: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
