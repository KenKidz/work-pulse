from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Query

from app.dependencies import (
    GoalServiceDep,
    IdentityDep,
    ReviewServiceDep,
    SkillServiceDep,
)
from app.domains.performance.policies import (
    ensure_can_manage_goals,
    ensure_can_manage_skills,
    ensure_can_record_skills,
    ensure_can_run_reviews,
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
from app.shared.pagination import PageParamsDep

router = APIRouter()


def _now() -> datetime:
    return datetime.now(UTC)


@router.post(
    "/performance/goals",
    response_model=Goal,
    operation_id="createGoal",
    status_code=201,
)
async def create_goal(
    payload: GoalCreate,
    identity: IdentityDep,
    service: GoalServiceDep,
) -> Goal:
    ensure_can_manage_goals(identity)
    return await service.create_goal(identity, payload, _now())


@router.get(
    "/performance/goals",
    response_model=GoalListPage,
    operation_id="listGoals",
)
async def list_goals(
    identity: IdentityDep,
    service: GoalServiceDep,
    page: PageParamsDep,
    employee_id: UUID | None = Query(default=None),
    status: GoalStatus | None = Query(default=None),
) -> GoalListPage:
    return await service.list_goals(
        identity,
        employee_id=employee_id,
        status=status,
        page=page,
    )


@router.get(
    "/performance/goals/{id}",
    response_model=Goal,
    operation_id="getGoal",
)
async def get_goal(
    id: UUID,
    identity: IdentityDep,
    service: GoalServiceDep,
) -> Goal:
    return await service.get_goal(identity, id)


@router.patch(
    "/performance/goals/{id}",
    response_model=Goal,
    operation_id="updateGoal",
)
async def update_goal(
    id: UUID,
    payload: GoalUpdate,
    identity: IdentityDep,
    service: GoalServiceDep,
) -> Goal:
    ensure_can_manage_goals(identity)
    return await service.update_goal(identity, id, payload, _now())


@router.post(
    "/performance/goals/{id}/activate",
    response_model=Goal,
    operation_id="activateGoal",
)
async def activate_goal(
    id: UUID,
    identity: IdentityDep,
    service: GoalServiceDep,
) -> Goal:
    ensure_can_manage_goals(identity)
    return await service.activate_goal(identity, id, _now())


@router.post(
    "/performance/goals/{id}/complete",
    response_model=Goal,
    operation_id="completeGoal",
)
async def complete_goal(
    id: UUID,
    identity: IdentityDep,
    service: GoalServiceDep,
) -> Goal:
    ensure_can_manage_goals(identity)
    return await service.complete_goal(identity, id, _now())


@router.post(
    "/performance/goals/{id}/cancel",
    response_model=Goal,
    operation_id="cancelGoal",
)
async def cancel_goal(
    id: UUID,
    identity: IdentityDep,
    service: GoalServiceDep,
) -> Goal:
    ensure_can_manage_goals(identity)
    return await service.cancel_goal(identity, id, _now())


@router.post(
    "/performance/reviews",
    response_model=Review,
    operation_id="createReview",
    status_code=201,
)
async def create_review(
    payload: ReviewCreate,
    identity: IdentityDep,
    service: ReviewServiceDep,
) -> Review:
    ensure_can_run_reviews(identity, payload.employee_id)
    return await service.create_review(identity, payload, _now())


@router.get(
    "/performance/reviews",
    response_model=ReviewListPage,
    operation_id="listReviews",
)
async def list_reviews(
    identity: IdentityDep,
    service: ReviewServiceDep,
    page: PageParamsDep,
    employee_id: UUID | None = Query(default=None),
    status: ReviewStatus | None = Query(default=None),
    feedback_for_me: bool = Query(default=False),
) -> ReviewListPage:
    return await service.list_reviews(
        identity,
        employee_id=employee_id,
        status=status,
        feedback_for_me=feedback_for_me,
        page=page,
    )


@router.get(
    "/performance/reviews/{id}",
    response_model=Review,
    operation_id="getReview",
)
async def get_review(
    id: UUID,
    identity: IdentityDep,
    service: ReviewServiceDep,
) -> Review:
    return await service.get_review(identity, id)


@router.patch(
    "/performance/reviews/{id}",
    response_model=Review,
    operation_id="updateReview",
)
async def update_review(
    id: UUID,
    payload: ReviewUpdate,
    identity: IdentityDep,
    service: ReviewServiceDep,
) -> Review:
    ensure_can_run_reviews(identity)
    return await service.update_review(identity, id, payload, _now())


@router.post(
    "/performance/reviews/{id}/complete",
    response_model=Review,
    operation_id="completeReview",
)
async def complete_review(
    id: UUID,
    identity: IdentityDep,
    service: ReviewServiceDep,
) -> Review:
    ensure_can_run_reviews(identity)
    return await service.complete_review(identity, id, _now())


@router.post(
    "/performance/reviews/{id}/cancel",
    response_model=Review,
    operation_id="cancelReview",
)
async def cancel_review(
    id: UUID,
    identity: IdentityDep,
    service: ReviewServiceDep,
) -> Review:
    ensure_can_run_reviews(identity)
    return await service.cancel_review(identity, id, _now())


@router.post(
    "/performance/reviews/{id}/feedback",
    response_model=ReviewFeedback,
    operation_id="submitReviewFeedback",
    status_code=201,
)
async def submit_review_feedback(
    id: UUID,
    payload: ReviewFeedbackCreate,
    identity: IdentityDep,
    service: ReviewServiceDep,
) -> ReviewFeedback:
    return await service.submit_feedback(identity, id, payload, _now())


@router.get(
    "/performance/reviews/{id}/feedback",
    response_model=ReviewFeedbackList,
    operation_id="listReviewFeedback",
)
async def list_review_feedback(
    id: UUID,
    identity: IdentityDep,
    service: ReviewServiceDep,
) -> ReviewFeedbackList:
    return await service.list_review_feedback(identity, id)


@router.post(
    "/performance/skills",
    response_model=Skill,
    operation_id="createSkill",
    status_code=201,
)
async def create_skill(
    payload: SkillCreate,
    identity: IdentityDep,
    service: SkillServiceDep,
) -> Skill:
    ensure_can_manage_skills(identity)
    return await service.create_skill(identity, payload, _now())


@router.get(
    "/performance/skills",
    response_model=SkillListPage,
    operation_id="listSkills",
)
async def list_skills(
    identity: IdentityDep,
    service: SkillServiceDep,
    page: PageParamsDep,
    q: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
) -> SkillListPage:
    return await service.list_skills(
        identity,
        q=q,
        include_archived=include_archived,
        page=page,
    )


@router.patch(
    "/performance/skills/{id}",
    response_model=Skill,
    operation_id="updateSkill",
)
async def update_skill(
    id: UUID,
    payload: SkillUpdate,
    identity: IdentityDep,
    service: SkillServiceDep,
) -> Skill:
    ensure_can_manage_skills(identity)
    return await service.update_skill(identity, id, payload, _now())


@router.post(
    "/performance/skills/{id}/archive",
    response_model=Skill,
    operation_id="archiveSkill",
)
async def archive_skill(
    id: UUID,
    identity: IdentityDep,
    service: SkillServiceDep,
) -> Skill:
    ensure_can_manage_skills(identity)
    return await service.archive_skill(identity, id, _now())


@router.post(
    "/performance/skills/{id}/restore",
    response_model=Skill,
    operation_id="restoreSkill",
)
async def restore_skill(
    id: UUID,
    identity: IdentityDep,
    service: SkillServiceDep,
) -> Skill:
    ensure_can_manage_skills(identity)
    return await service.restore_skill(identity, id, _now())


@router.post(
    "/performance/employees/{employee_id}/skills",
    response_model=EmployeeSkill,
    operation_id="recordEmployeeSkill",
    status_code=201,
)
async def record_employee_skill(
    employee_id: UUID,
    payload: EmployeeSkillCreate,
    identity: IdentityDep,
    service: SkillServiceDep,
) -> EmployeeSkill:
    ensure_can_record_skills(identity)
    return await service.record_employee_skill(identity, employee_id, payload, _now())


@router.get(
    "/performance/employees/{employee_id}/skills",
    response_model=EmployeeSkillList,
    operation_id="listEmployeeSkills",
)
async def list_employee_skills(
    employee_id: UUID,
    identity: IdentityDep,
    service: SkillServiceDep,
) -> EmployeeSkillList:
    return await service.list_employee_skills(identity, employee_id)


@router.patch(
    "/performance/employees/{employee_id}/skills/{skill_id}",
    response_model=EmployeeSkill,
    operation_id="updateEmployeeSkill",
)
async def update_employee_skill(
    employee_id: UUID,
    skill_id: UUID,
    payload: EmployeeSkillUpdate,
    identity: IdentityDep,
    service: SkillServiceDep,
) -> EmployeeSkill:
    ensure_can_record_skills(identity)
    return await service.update_employee_skill(
        identity, employee_id, skill_id, payload, _now()
    )


@router.delete(
    "/performance/employees/{employee_id}/skills/{skill_id}",
    operation_id="removeEmployeeSkill",
    status_code=204,
)
async def remove_employee_skill(
    employee_id: UUID,
    skill_id: UUID,
    identity: IdentityDep,
    service: SkillServiceDep,
) -> None:
    ensure_can_record_skills(identity)
    await service.remove_employee_skill(identity, employee_id, skill_id, _now())
