from collections.abc import Sequence
from datetime import date, datetime
from typing import Any
from uuid import UUID

from uuid_utils.compat import uuid7

from app.domains.performance import events
from app.domains.performance.exceptions import (
    EmployeeNotActiveError,
    EmployeeNotFoundError,
    EmployeeSkillExistsError,
    FeedbackAlreadySubmittedError,
    FeedbackProviderInvalidError,
    GoalNotActiveError,
    GoalNotDraftError,
    GoalNotFoundError,
    GoalTerminalError,
    PerformanceDeniedError,
    PerformanceValidationError,
    ReviewIncompleteError,
    ReviewNotDraftError,
    ReviewNotFoundError,
    SkillArchivedError,
    SkillNameTakenError,
    SkillNotFoundError,
)
from app.domains.performance.policies import (
    ensure_can_manage_goals,
    ensure_can_manage_skills,
    ensure_can_nominate,
    ensure_can_record_skills,
    ensure_can_run_reviews,
    ensure_can_view_feedback,
    is_management,
)
from app.domains.performance.repository import (
    EmployeeScope,
    GoalFilters,
    PerformanceRepository,
    ReviewFilters,
    SkillFilters,
)
from app.domains.performance.schemas import (
    EmployeeSkill,
    EmployeeSkillCreate,
    EmployeeSkillList,
    EmployeeSkillUpdate,
    Goal,
    GoalCreate,
    GoalListPage,
    GoalStatus,
    GoalUpdate,
    Review,
    ReviewCreate,
    ReviewFeedback,
    ReviewFeedbackCreate,
    ReviewFeedbackList,
    ReviewListPage,
    ReviewStatus,
    ReviewUpdate,
    Skill,
    SkillCreate,
    SkillListPage,
    SkillUpdate,
)
from app.shared.audit import AuditEntryCreate, AuditWriter
from app.shared.identity import Identity, Role
from app.shared.outbox import EventOutbox
from app.shared.pagination import PageParams

PII_CHANGED = "changed"
_TERMINAL_GOAL_STATUSES = (GoalStatus.COMPLETED, GoalStatus.CANCELLED)
_GOAL_PII_FIELDS = frozenset({"title", "description"})


def _value(value: object) -> object:
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, GoalStatus):
        return value.value
    return value


def _without_providers(review: Review) -> Review:
    return review.model_copy(update={"feedback_provider_ids": None})


def _review_shell(review: Review) -> Review:
    return Review(
        id=review.id,
        employee_id=review.employee_id,
        period=None,
        rating=None,
        strengths=None,
        improvements=None,
        status=review.status,
        feedback_provider_ids=None,
        created_at=review.created_at,
        updated_at=review.updated_at,
        completed_at=review.completed_at,
    )


class GoalService:
    def __init__(
        self,
        repo: PerformanceRepository,
        scope: EmployeeScope,
        audit: AuditWriter,
        outbox: EventOutbox,
    ) -> None:
        self._repo = repo
        self._scope = scope
        self._audit = audit
        self._outbox = outbox

    async def create_goal(
        self, identity: Identity, payload: GoalCreate, now: datetime
    ) -> Goal:
        ensure_can_manage_goals(identity)
        subject_id = (
            payload.employee_id
            if payload.employee_id is not None
            else identity.employee_id
        )
        if subject_id is None:
            raise PerformanceDeniedError()
        await self._ensure_active_subject(identity, subject_id)

        goal = await self._repo.create_goal(
            identity.tenant_id,
            uuid7(),
            employee_id=subject_id,
            title=payload.title,
            description=payload.description,
            due_date=payload.due_date,
            progress_pct=payload.progress_pct,
        )

        await self._outbox.append(
            events.goal_created(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                goal_id=goal.id,
                employee_id=goal.employee_id,
            )
        )
        changes: dict[str, Any] = {
            "employee_id": {"old": None, "new": str(goal.employee_id)},
            "status": {"old": None, "new": goal.status.value},
            "progress_pct": {"old": None, "new": goal.progress_pct},
            "title": PII_CHANGED,
        }
        if goal.due_date is not None:
            changes["due_date"] = {"old": None, "new": goal.due_date.isoformat()}
        if goal.description is not None:
            changes["description"] = PII_CHANGED
        await self._write_audit(identity, "goal.created", goal.id, now, changes)
        return goal

    async def update_goal(
        self,
        identity: Identity,
        goal_id: UUID,
        payload: GoalUpdate,
        now: datetime,
    ) -> Goal:
        ensure_can_manage_goals(identity)
        existing = await self._manageable_goal(identity, goal_id)
        if existing.status in _TERMINAL_GOAL_STATUSES:
            raise GoalTerminalError()

        changes = payload.model_dump(exclude_unset=True)
        if not changes:
            return existing

        updated = await self._repo.update_goal(
            identity.tenant_id, goal_id, now=now, **changes
        )
        if updated is None:
            raise GoalTerminalError()

        audit_changes: dict[str, Any] = {}
        for field in changes:
            if field in _GOAL_PII_FIELDS:
                audit_changes[field] = PII_CHANGED
            else:
                audit_changes[field] = {
                    "old": _value(getattr(existing, field)),
                    "new": _value(getattr(updated, field)),
                }
        await self._write_audit(identity, "goal.updated", goal_id, now, audit_changes)
        return updated

    async def activate_goal(
        self, identity: Identity, goal_id: UUID, now: datetime
    ) -> Goal:
        ensure_can_manage_goals(identity)
        existing = await self._manageable_goal(identity, goal_id)
        if existing.status is not GoalStatus.DRAFT:
            raise GoalNotDraftError()

        updated = await self._repo.transition_goal_activate(
            identity.tenant_id, goal_id, now=now
        )
        if updated is None:
            raise GoalNotDraftError()

        await self._outbox.append(
            events.goal_activated(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                goal_id=updated.id,
                employee_id=updated.employee_id,
            )
        )
        await self._write_audit(
            identity,
            "goal.activated",
            updated.id,
            now,
            {
                "status": {
                    "old": existing.status.value,
                    "new": updated.status.value,
                }
            },
        )
        return updated

    async def complete_goal(
        self, identity: Identity, goal_id: UUID, now: datetime
    ) -> Goal:
        ensure_can_manage_goals(identity)
        existing = await self._manageable_goal(identity, goal_id)
        if existing.status is not GoalStatus.ACTIVE:
            raise GoalNotActiveError()

        updated = await self._repo.transition_goal_complete(
            identity.tenant_id, goal_id, now=now
        )
        if updated is None:
            raise GoalNotActiveError()

        await self._outbox.append(
            events.goal_completed(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                goal_id=updated.id,
                employee_id=updated.employee_id,
            )
        )
        await self._write_audit(
            identity,
            "goal.completed",
            updated.id,
            now,
            {
                "status": {
                    "old": existing.status.value,
                    "new": updated.status.value,
                }
            },
        )
        return updated

    async def cancel_goal(
        self, identity: Identity, goal_id: UUID, now: datetime
    ) -> Goal:
        ensure_can_manage_goals(identity)
        existing = await self._manageable_goal(identity, goal_id)
        if existing.status in _TERMINAL_GOAL_STATUSES:
            raise GoalTerminalError()

        updated = await self._repo.transition_goal_cancel(
            identity.tenant_id,
            goal_id,
            from_status=existing.status,
            now=now,
        )
        if updated is None:
            raise GoalTerminalError()

        await self._outbox.append(
            events.goal_cancelled(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                goal_id=updated.id,
                employee_id=updated.employee_id,
            )
        )
        await self._write_audit(
            identity,
            "goal.cancelled",
            updated.id,
            now,
            {
                "status": {
                    "old": existing.status.value,
                    "new": updated.status.value,
                }
            },
        )
        return updated

    async def list_goals(
        self,
        identity: Identity,
        *,
        employee_id: UUID | None = None,
        status: GoalStatus | None = None,
        page: PageParams,
    ) -> GoalListPage:
        visible = await self._list_scope(identity, employee_id)
        filters = GoalFilters(
            employee_id=employee_id,
            status=status,
            visible_employee_ids=visible,
        )
        items, total = await self._repo.list_goals(identity.tenant_id, filters, page)
        return GoalListPage(items=list(items), page=page.make_page(total))

    async def get_goal(self, identity: Identity, goal_id: UUID) -> Goal:
        goal = await self._repo.get_goal(identity.tenant_id, goal_id)
        if goal is None or not await self._visible_subject(identity, goal.employee_id):
            raise GoalNotFoundError()
        return goal

    async def _ensure_active_subject(
        self, identity: Identity, employee_id: UUID
    ) -> None:
        facts = await self._repo.employee_facts(identity.tenant_id, employee_id)
        if facts is None:
            raise EmployeeNotFoundError()
        if not await self._visible_subject(identity, employee_id):
            raise EmployeeNotFoundError()
        if not facts.active:
            raise EmployeeNotActiveError()

    async def _manageable_goal(self, identity: Identity, goal_id: UUID) -> Goal:
        goal = await self._repo.get_goal(identity.tenant_id, goal_id)
        if goal is None or not await self._visible_subject(identity, goal.employee_id):
            raise GoalNotFoundError()
        return goal

    async def _visible_subject(self, identity: Identity, employee_id: UUID) -> bool:
        if identity.role in (Role.EMPLOYEE, Role.FINANCE):
            return (
                identity.employee_id is not None and employee_id == identity.employee_id
            )
        if identity.role is Role.MANAGER:
            if identity.employee_id is None:
                return False
            visible = await self._scope.visible_employee_ids(
                identity.tenant_id, identity.employee_id
            )
            return employee_id in visible
        return True

    async def _list_scope(
        self, identity: Identity, employee_id: UUID | None
    ) -> Sequence[UUID] | None:
        if identity.role in (Role.EMPLOYEE, Role.FINANCE):
            if identity.employee_id is None:
                if employee_id is not None:
                    raise EmployeeNotFoundError()
                return []
            if employee_id is not None and employee_id != identity.employee_id:
                raise EmployeeNotFoundError()
            return [identity.employee_id]
        if identity.role is Role.MANAGER:
            visible = await self._scope.visible_employee_ids(
                identity.tenant_id, identity.employee_id
            )
            if employee_id is not None:
                if employee_id not in visible:
                    raise EmployeeNotFoundError()
                return [employee_id]
            return visible
        if employee_id is not None:
            if await self._repo.employee_facts(identity.tenant_id, employee_id) is None:
                raise EmployeeNotFoundError()
            return [employee_id]
        return None

    async def _write_audit(
        self,
        identity: Identity,
        action: str,
        goal_id: UUID,
        now: datetime,
        changes: dict[str, Any],
    ) -> None:
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action=action,
                entity_type="goal",
                entity_id=goal_id,
                occurred_at=now,
                changes=changes,
            )
        )


class ReviewService:
    def __init__(
        self,
        repo: PerformanceRepository,
        scope: EmployeeScope,
        audit: AuditWriter,
        outbox: EventOutbox,
    ) -> None:
        self._repo = repo
        self._scope = scope
        self._audit = audit
        self._outbox = outbox

    async def create_review(
        self, identity: Identity, payload: ReviewCreate, now: datetime
    ) -> Review:
        ensure_can_run_reviews(identity, payload.employee_id)
        await self._ensure_reviewable_subject(identity, payload.employee_id)
        provider_ids = await self._validate_providers(
            identity,
            subject_id=payload.employee_id,
            author_employee_id=identity.employee_id,
            provider_ids=payload.feedback_provider_ids,
        )

        review = await self._repo.create_review(
            identity.tenant_id,
            uuid7(),
            employee_id=payload.employee_id,
            author_id=identity.actor_id,
            period=payload.period,
            rating=None,
            strengths=None,
            improvements=None,
            feedback_provider_ids=provider_ids,
        )

        await self._outbox.append(
            events.review_started(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                review_id=review.id,
                employee_id=review.employee_id,
            )
        )
        changes: dict[str, Any] = {
            "employee_id": {"old": None, "new": str(review.employee_id)},
            "status": {"old": None, "new": review.status.value},
            "feedback_provider_ids": {
                "old": [],
                "new": [str(provider_id) for provider_id in provider_ids],
            },
        }
        if review.period is not None:
            changes["period"] = PII_CHANGED
        await self._write_audit(
            identity, "review.started", "review", review.id, now, changes
        )
        return review

    async def update_review(
        self,
        identity: Identity,
        review_id: UUID,
        payload: ReviewUpdate,
        now: datetime,
    ) -> Review:
        ensure_can_run_reviews(identity)
        existing, author_id = await self._manageable_review(identity, review_id)
        if existing.status is not ReviewStatus.DRAFT:
            raise ReviewNotDraftError()

        changes = payload.model_dump(exclude_unset=True)
        provider_ids = changes.pop("feedback_provider_ids", None)
        wanted: list[UUID] | None = None
        if provider_ids is not None:
            author_employee_id = await self._repo.user_employee_id(
                identity.tenant_id, author_id
            )
            wanted = await self._validate_providers(
                identity,
                subject_id=existing.employee_id,
                author_employee_id=author_employee_id,
                provider_ids=provider_ids,
            )

        provider_changed = wanted is not None and set(wanted) != set(
            existing.feedback_provider_ids or []
        )
        if not changes and not provider_changed:
            return existing

        removed = set(existing.feedback_provider_ids or []) - set(wanted or [])
        if provider_changed and removed:
            filed = set(
                await self._repo.feedback_author_ids(identity.tenant_id, review_id)
            )
            if removed & filed:
                raise FeedbackAlreadySubmittedError()

        updated = existing
        if changes:
            row = await self._repo.update_review(
                identity.tenant_id, review_id, now=now, **changes
            )
            if row is None:
                raise ReviewNotDraftError()
            updated = row

        if provider_changed and wanted is not None:
            replaced = await self._repo.replace_review_providers(
                identity.tenant_id, review_id, employee_ids=wanted, now=now
            )
            if not replaced:
                raise ReviewNotDraftError()
            refreshed = await self._repo.get_review(identity.tenant_id, review_id)
            if refreshed is not None:
                updated = refreshed

        audit_changes: dict[str, Any] = dict.fromkeys(changes, PII_CHANGED)
        if provider_changed:
            audit_changes["feedback_provider_ids"] = {
                "old": [
                    str(provider_id)
                    for provider_id in existing.feedback_provider_ids or []
                ],
                "new": [
                    str(provider_id)
                    for provider_id in updated.feedback_provider_ids or []
                ],
            }
        await self._write_audit(
            identity, "review.updated", "review", review_id, now, audit_changes
        )
        return updated

    async def complete_review(
        self, identity: Identity, review_id: UUID, now: datetime
    ) -> Review:
        ensure_can_run_reviews(identity)
        existing, _ = await self._manageable_review(identity, review_id)
        if existing.status is not ReviewStatus.DRAFT:
            raise ReviewNotDraftError()
        if existing.rating is None:
            raise ReviewIncompleteError()

        updated = await self._repo.transition_review_complete(
            identity.tenant_id, review_id, now=now
        )
        if updated is None:
            current = await self._repo.get_review(identity.tenant_id, review_id)
            if (
                current is not None
                and current.status is ReviewStatus.DRAFT
                and current.rating is None
            ):
                raise ReviewIncompleteError()
            raise ReviewNotDraftError()

        await self._outbox.append(
            events.review_completed(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                review_id=updated.id,
                employee_id=updated.employee_id,
            )
        )
        await self._write_audit(
            identity,
            "review.completed",
            "review",
            updated.id,
            now,
            {
                "status": {
                    "old": existing.status.value,
                    "new": updated.status.value,
                }
            },
        )
        return updated

    async def cancel_review(
        self, identity: Identity, review_id: UUID, now: datetime
    ) -> Review:
        ensure_can_run_reviews(identity)
        existing, _ = await self._manageable_review(identity, review_id)
        if existing.status is not ReviewStatus.DRAFT:
            raise ReviewNotDraftError()

        updated = await self._repo.transition_review_cancel(
            identity.tenant_id, review_id, now=now
        )
        if updated is None:
            raise ReviewNotDraftError()

        await self._outbox.append(
            events.review_cancelled(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                review_id=updated.id,
                employee_id=updated.employee_id,
            )
        )
        await self._write_audit(
            identity,
            "review.cancelled",
            "review",
            updated.id,
            now,
            {
                "status": {
                    "old": existing.status.value,
                    "new": updated.status.value,
                }
            },
        )
        return updated

    async def submit_feedback(
        self,
        identity: Identity,
        review_id: UUID,
        payload: ReviewFeedbackCreate,
        now: datetime,
    ) -> ReviewFeedback:
        record = await self._repo.get_review_with_author(identity.tenant_id, review_id)
        if record is None:
            raise ReviewNotFoundError()
        review = record.review
        if identity.actor_id == record.author_id:
            raise PerformanceDeniedError()

        provider_id = identity.employee_id
        if (
            provider_id is None
            or provider_id == review.employee_id
            or provider_id not in (review.feedback_provider_ids or [])
        ):
            raise PerformanceDeniedError()
        if review.status is not ReviewStatus.DRAFT:
            raise ReviewNotDraftError()
        if provider_id in set(
            await self._repo.feedback_author_ids(identity.tenant_id, review_id)
        ):
            raise FeedbackAlreadySubmittedError()

        feedback = await self._repo.create_feedback(
            identity.tenant_id,
            uuid7(),
            review_id=review_id,
            author_id=provider_id,
            comment=payload.comment,
            now=now,
        )
        if feedback is None:
            raise ReviewNotDraftError()

        await self._outbox.append(
            events.feedback_submitted(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                occurred_at=now,
                feedback_id=feedback.id,
                review_id=review_id,
                employee_id=review.employee_id,
            )
        )
        await self._write_audit(
            identity,
            "feedback.submitted",
            "feedback",
            feedback.id,
            now,
            {
                "review_id": {"old": None, "new": str(review_id)},
                "author_id": {"old": None, "new": str(provider_id)},
                "comment": PII_CHANGED,
            },
        )
        return feedback

    async def get_review(self, identity: Identity, review_id: UUID) -> Review:
        record = await self._repo.get_review_with_author(identity.tenant_id, review_id)
        if record is None:
            raise ReviewNotFoundError()
        return await self._serialize_review(identity, record.review, record.author_id)

    async def list_reviews(
        self,
        identity: Identity,
        *,
        employee_id: UUID | None = None,
        status: ReviewStatus | None = None,
        feedback_for_me: bool = False,
        page: PageParams,
    ) -> ReviewListPage:
        if feedback_for_me:
            return await self._list_feedback_worklist(
                identity, employee_id=employee_id, status=status, page=page
            )

        (
            visible,
            completed_only,
            hidden_non_completed,
            author_id,
            narrowed,
        ) = await self._list_scope(identity, employee_id)
        filters = ReviewFilters(
            employee_id=employee_id,
            status=narrowed if narrowed is not None else status,
            visible_employee_ids=visible,
            completed_only_employee_ids=completed_only,
            hidden_non_completed_employee_ids=hidden_non_completed,
            author_id=author_id,
        )
        items, total = await self._repo.list_reviews(identity.tenant_id, filters, page)
        return ReviewListPage(
            items=self._serialize_rows(identity, items, provider_worklist=False),
            page=page.make_page(total),
        )

    async def list_review_feedback(
        self, identity: Identity, review_id: UUID
    ) -> ReviewFeedbackList:
        record = await self._repo.get_review_with_author(identity.tenant_id, review_id)
        if record is None:
            raise ReviewNotFoundError()
        review = record.review
        is_author = record.author_id == identity.actor_id
        is_provider = identity.employee_id is not None and identity.employee_id in (
            review.feedback_provider_ids or []
        )
        is_subject = (
            identity.employee_id is not None
            and identity.employee_id == review.employee_id
        )
        ensure_can_view_feedback(
            identity,
            is_author=is_author,
            is_provider=is_provider,
            is_subject=is_subject,
        )

        only_author = (
            None if is_management(identity) or is_author else identity.employee_id
        )
        items = await self._repo.list_feedback(
            identity.tenant_id, review_id, author_id=only_author
        )
        return ReviewFeedbackList(items=list(items))

    async def _list_feedback_worklist(
        self,
        identity: Identity,
        *,
        employee_id: UUID | None,
        status: ReviewStatus | None,
        page: PageParams,
    ) -> ReviewListPage:
        if status is not None and status is not ReviewStatus.DRAFT:
            raise PerformanceValidationError()
        if employee_id is not None:
            if await self._repo.employee_facts(identity.tenant_id, employee_id) is None:
                raise EmployeeNotFoundError()
        if identity.employee_id is None:
            return ReviewListPage(items=[], page=page.make_page(0))

        filters = ReviewFilters(
            employee_id=employee_id,
            status=ReviewStatus.DRAFT,
            feedback_provider_id=identity.employee_id,
        )
        items, total = await self._repo.list_reviews(identity.tenant_id, filters, page)
        return ReviewListPage(
            items=self._serialize_rows(
                identity,
                items,
                provider_worklist=True,
                visible_ids=await self._manager_visible(identity),
            ),
            page=page.make_page(total),
        )

    async def _list_scope(
        self, identity: Identity, employee_id: UUID | None
    ) -> tuple[
        Sequence[UUID] | None,
        Sequence[UUID] | None,
        Sequence[UUID] | None,
        UUID | None,
        ReviewStatus | None,
    ]:
        hidden = [identity.employee_id] if identity.employee_id is not None else None
        if identity.role in (Role.EMPLOYEE, Role.FINANCE):
            if identity.employee_id is None:
                if employee_id is not None:
                    raise EmployeeNotFoundError()
                return [], None, None, None, ReviewStatus.COMPLETED
            if employee_id is not None and employee_id != identity.employee_id:
                raise EmployeeNotFoundError()
            return (
                [identity.employee_id],
                None,
                hidden,
                None,
                ReviewStatus.COMPLETED,
            )

        if identity.role is Role.MANAGER:
            visible = set(await self._manager_visible(identity))
            if employee_id is not None and employee_id not in visible:
                raise EmployeeNotFoundError()
            direct_reports = [
                visible_id
                for visible_id in visible
                if visible_id != identity.employee_id
            ]
            completed_only = (
                [identity.employee_id]
                if identity.employee_id is not None and identity.employee_id in visible
                else []
            )
            return direct_reports, completed_only, hidden, identity.actor_id, None

        if employee_id is not None:
            if await self._repo.employee_facts(identity.tenant_id, employee_id) is None:
                raise EmployeeNotFoundError()
        return None, None, hidden, None, None

    def _serialize_rows(
        self,
        identity: Identity,
        rows: Sequence[Review],
        *,
        provider_worklist: bool,
        visible_ids: set[UUID] | None = None,
    ) -> list[Review]:
        items: list[Review] = []
        for row in rows:
            is_subject = (
                identity.employee_id is not None
                and identity.employee_id == row.employee_id
            )
            if provider_worklist and not is_management(identity):
                if (
                    is_subject
                    or visible_ids is None
                    or row.employee_id not in visible_ids
                ):
                    items.append(_review_shell(row))
                    continue
                items.append(row)
                continue
            items.append(_without_providers(row) if is_subject else row)
        return items

    async def _ensure_reviewable_subject(
        self, identity: Identity, employee_id: UUID
    ) -> None:
        facts = await self._repo.employee_facts(identity.tenant_id, employee_id)
        if facts is None:
            raise EmployeeNotFoundError()
        if identity.role is Role.MANAGER:
            visible = await self._manager_visible(identity)
            if employee_id not in visible:
                raise EmployeeNotFoundError()
        if not facts.active:
            raise EmployeeNotActiveError()

    async def _validate_providers(
        self,
        identity: Identity,
        *,
        subject_id: UUID,
        author_employee_id: UUID | None,
        provider_ids: Sequence[UUID],
    ) -> list[UUID]:
        providers = list(dict.fromkeys(provider_ids))
        ineligible = {subject_id}
        for candidate in (identity.employee_id, author_employee_id):
            if candidate is not None:
                ineligible.add(candidate)
        facts_by_id = await self._repo.employee_facts_many(
            identity.tenant_id, providers
        )
        for provider_id in providers:
            if provider_id in ineligible:
                raise FeedbackProviderInvalidError()
            facts = facts_by_id.get(provider_id)
            if facts is None:
                raise EmployeeNotFoundError()
            if not facts.active:
                raise FeedbackProviderInvalidError()
        return providers

    async def _manageable_review(
        self, identity: Identity, review_id: UUID
    ) -> tuple[Review, UUID]:
        record = await self._repo.get_review_with_author(identity.tenant_id, review_id)
        if record is None:
            raise ReviewNotFoundError()
        review = record.review
        if (
            identity.employee_id is not None
            and identity.employee_id == review.employee_id
        ):
            raise PerformanceDeniedError()
        ensure_can_nominate(identity, is_author=record.author_id == identity.actor_id)
        return review, record.author_id

    async def _serialize_review(
        self, identity: Identity, review: Review, author_id: UUID | None
    ) -> Review:
        if (
            identity.employee_id is not None
            and identity.employee_id == review.employee_id
        ):
            if review.status is not ReviewStatus.COMPLETED:
                raise ReviewNotFoundError()
            return _without_providers(review)
        if is_management(identity) or (
            author_id is not None and author_id == identity.actor_id
        ):
            return review
        if (
            identity.employee_id is not None
            and review.employee_id in await self._manager_visible(identity)
        ):
            return review
        if identity.employee_id is not None and identity.employee_id in (
            review.feedback_provider_ids or []
        ):
            if review.status is ReviewStatus.DRAFT:
                return _review_shell(review)
        raise ReviewNotFoundError()

    async def _manager_visible(self, identity: Identity) -> set[UUID]:
        if identity.role is not Role.MANAGER or identity.employee_id is None:
            return set()
        return set(
            await self._scope.visible_employee_ids(
                identity.tenant_id, identity.employee_id
            )
        )

    async def _write_audit(
        self,
        identity: Identity,
        action: str,
        entity_type: str,
        entity_id: UUID,
        now: datetime,
        changes: dict[str, Any],
    ) -> None:
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                occurred_at=now,
                changes=changes,
            )
        )


class SkillService:
    def __init__(
        self,
        repo: PerformanceRepository,
        scope: EmployeeScope,
        audit: AuditWriter,
    ) -> None:
        self._repo = repo
        self._scope = scope
        self._audit = audit

    async def create_skill(
        self, identity: Identity, payload: SkillCreate, now: datetime
    ) -> Skill:
        ensure_can_manage_skills(identity)
        if await self._repo.skill_name_taken(identity.tenant_id, payload.name):
            raise SkillNameTakenError()
        skill = await self._repo.create_skill(
            identity.tenant_id,
            uuid7(),
            name=payload.name,
            description=payload.description,
        )
        changes: dict[str, Any] = {"name": {"old": None, "new": skill.name}}
        if skill.description is not None:
            changes["description"] = PII_CHANGED
        await self._write_audit(identity, "skill.created", skill.id, now, changes)
        return skill

    async def list_skills(
        self,
        identity: Identity,
        *,
        q: str | None = None,
        include_archived: bool = False,
        page: PageParams,
    ) -> SkillListPage:
        filters = SkillFilters(q=q, include_archived=include_archived)
        items, total = await self._repo.list_skills(identity.tenant_id, filters, page)
        return SkillListPage(items=list(items), page=page.make_page(total))

    async def update_skill(
        self,
        identity: Identity,
        skill_id: UUID,
        payload: SkillUpdate,
        now: datetime,
    ) -> Skill:
        ensure_can_manage_skills(identity)
        existing = await self._skill(skill_id, identity)
        changes = payload.model_dump(exclude_unset=True)
        if not changes:
            return existing
        if "name" in changes and await self._repo.skill_name_taken(
            identity.tenant_id, changes["name"], exclude_id=skill_id
        ):
            raise SkillNameTakenError()

        updated = await self._repo.update_skill(
            identity.tenant_id, skill_id, now=now, **changes
        )
        if updated is None:
            raise SkillNotFoundError()

        audit_changes: dict[str, Any] = {}
        for field in changes:
            if field == "description":
                audit_changes[field] = PII_CHANGED
            else:
                audit_changes[field] = {
                    "old": getattr(existing, field),
                    "new": getattr(updated, field),
                }
        await self._write_audit(identity, "skill.updated", skill_id, now, audit_changes)
        return updated

    async def archive_skill(
        self, identity: Identity, skill_id: UUID, now: datetime
    ) -> Skill:
        ensure_can_manage_skills(identity)
        existing = await self._skill(skill_id, identity)
        result = await self._repo.archive_skill(identity.tenant_id, skill_id, now=now)
        if result is None:
            raise SkillNotFoundError()
        if result.changed:
            await self._write_audit(
                identity,
                "skill.archived",
                skill_id,
                now,
                {
                    "archived_at": {
                        "old": _value(existing.archived_at),
                        "new": _value(result.skill.archived_at),
                    }
                },
            )
        return result.skill

    async def restore_skill(
        self, identity: Identity, skill_id: UUID, now: datetime
    ) -> Skill:
        ensure_can_manage_skills(identity)
        existing = await self._skill(skill_id, identity)
        result = await self._repo.restore_skill(identity.tenant_id, skill_id, now=now)
        if result is None:
            raise SkillNotFoundError()
        if result.changed:
            await self._write_audit(
                identity,
                "skill.restored",
                skill_id,
                now,
                {
                    "archived_at": {
                        "old": _value(existing.archived_at),
                        "new": _value(result.skill.archived_at),
                    }
                },
            )
        return result.skill

    async def record_employee_skill(
        self,
        identity: Identity,
        employee_id: UUID,
        payload: EmployeeSkillCreate,
        now: datetime,
    ) -> EmployeeSkill:
        ensure_can_record_skills(identity)
        await self._ensure_employee(identity, employee_id)
        skill = await self._skill(payload.skill_id, identity)
        if skill.archived_at is not None:
            raise SkillArchivedError()
        if (
            await self._repo.get_employee_skill(
                identity.tenant_id, employee_id, payload.skill_id
            )
            is not None
        ):
            raise EmployeeSkillExistsError()

        row = await self._repo.record_employee_skill(
            identity.tenant_id,
            employee_id=employee_id,
            skill_id=payload.skill_id,
            proficiency=payload.proficiency,
            note=payload.note,
        )
        changes: dict[str, Any] = {
            "employee_id": {"old": None, "new": str(employee_id)},
            "skill_id": {"old": None, "new": str(payload.skill_id)},
            "proficiency": {"old": None, "new": row.proficiency},
        }
        if row.note is not None:
            changes["note"] = PII_CHANGED
        await self._write_audit(
            identity,
            "employee_skill.recorded",
            payload.skill_id,
            now,
            changes,
            entity_type="employee_skill",
        )
        return row

    async def list_employee_skills(
        self, identity: Identity, employee_id: UUID
    ) -> EmployeeSkillList:
        await self._ensure_employee(identity, employee_id)
        items = await self._repo.list_employee_skills(identity.tenant_id, employee_id)
        return EmployeeSkillList(items=list(items))

    async def update_employee_skill(
        self,
        identity: Identity,
        employee_id: UUID,
        skill_id: UUID,
        payload: EmployeeSkillUpdate,
        now: datetime,
    ) -> EmployeeSkill:
        ensure_can_record_skills(identity)
        await self._ensure_employee(identity, employee_id)
        existing = await self._repo.get_employee_skill(
            identity.tenant_id, employee_id, skill_id
        )
        if existing is None:
            raise SkillNotFoundError()

        updated = await self._repo.update_employee_skill(
            identity.tenant_id,
            employee_id,
            skill_id,
            proficiency=payload.proficiency,
            note=payload.note,
            now=now,
        )
        if updated is None:
            raise SkillNotFoundError()

        changes: dict[str, Any] = {
            "proficiency": {
                "old": existing.proficiency,
                "new": updated.proficiency,
            }
        }
        if "note" in payload.model_fields_set:
            changes["note"] = PII_CHANGED
        await self._write_audit(
            identity,
            "employee_skill.updated",
            skill_id,
            now,
            changes,
            entity_type="employee_skill",
        )
        return updated

    async def remove_employee_skill(
        self, identity: Identity, employee_id: UUID, skill_id: UUID, now: datetime
    ) -> None:
        ensure_can_record_skills(identity)
        await self._ensure_employee(identity, employee_id)
        existing = await self._repo.get_employee_skill(
            identity.tenant_id, employee_id, skill_id
        )
        if existing is None:
            raise SkillNotFoundError()

        removed = await self._repo.remove_employee_skill(
            identity.tenant_id, employee_id, skill_id
        )
        if not removed:
            raise SkillNotFoundError()

        await self._write_audit(
            identity,
            "employee_skill.removed",
            skill_id,
            now,
            {
                "employee_id": {"old": str(employee_id), "new": None},
                "skill_id": {"old": str(skill_id), "new": None},
                "proficiency": {"old": existing.proficiency, "new": None},
            },
            entity_type="employee_skill",
        )

    async def _skill(self, skill_id: UUID, identity: Identity) -> Skill:
        skill = await self._repo.get_skill(identity.tenant_id, skill_id)
        if skill is None:
            raise SkillNotFoundError()
        return skill

    async def _ensure_employee(self, identity: Identity, employee_id: UUID) -> None:
        facts = await self._repo.employee_facts(identity.tenant_id, employee_id)
        if facts is None or not await self._employee_visible(identity, employee_id):
            raise EmployeeNotFoundError()

    async def _employee_visible(self, identity: Identity, employee_id: UUID) -> bool:
        if identity.role in (Role.EMPLOYEE, Role.FINANCE):
            return (
                identity.employee_id is not None and employee_id == identity.employee_id
            )
        if identity.role is Role.MANAGER:
            if identity.employee_id is None:
                return False
            visible = await self._scope.visible_employee_ids(
                identity.tenant_id, identity.employee_id
            )
            return employee_id in visible
        return True

    async def _write_audit(
        self,
        identity: Identity,
        action: str,
        skill_id: UUID,
        now: datetime,
        changes: dict[str, Any],
        *,
        entity_type: str = "skill",
    ) -> None:
        await self._audit.write(
            AuditEntryCreate(
                tenant_id=identity.tenant_id,
                actor_id=identity.actor_id,
                action=action,
                entity_type=entity_type,
                entity_id=skill_id,
                occurred_at=now,
                changes=changes,
            )
        )
