from datetime import UTC, date, datetime
from uuid import UUID

from fastapi import APIRouter, Query

from app.dependencies import IdentityDep, OvertimeServiceDep
from app.domains.overtime.policies import ensure_can_approve, ensure_can_verify
from app.domains.overtime.schemas import (
    OvertimeDecision,
    OvertimeRequest,
    OvertimeRequestCreate,
    OvertimeRequestListPage,
    OvertimeRequestStatus,
)
from app.shared.pagination import PageParamsDep

router = APIRouter()


def _now() -> datetime:
    return datetime.now(UTC)


@router.post(
    "/overtime/requests",
    response_model=OvertimeRequest,
    operation_id="createOvertimeRequest",
    status_code=201,
)
async def create_overtime_request(
    payload: OvertimeRequestCreate,
    identity: IdentityDep,
    service: OvertimeServiceDep,
) -> OvertimeRequest:
    return await service.create_request(identity, payload, _now())


@router.get(
    "/overtime/requests",
    response_model=OvertimeRequestListPage,
    operation_id="listOvertimeRequests",
)
async def list_overtime_requests(
    identity: IdentityDep,
    service: OvertimeServiceDep,
    page: PageParamsDep,
    employee_id: UUID | None = Query(default=None),
    status: OvertimeRequestStatus | None = Query(default=None),
    from_: date | None = Query(default=None, alias="from"),
    to: date | None = Query(default=None),
) -> OvertimeRequestListPage:
    return await service.list_requests(
        identity,
        employee_id=employee_id,
        status=status,
        from_date=from_,
        to_date=to,
        page=page,
    )


@router.get(
    "/overtime/requests/{id}",
    response_model=OvertimeRequest,
    operation_id="getOvertimeRequest",
)
async def get_overtime_request(
    id: UUID,
    identity: IdentityDep,
    service: OvertimeServiceDep,
) -> OvertimeRequest:
    return await service.get_request(identity, id)


@router.post(
    "/overtime/requests/{id}/approve",
    response_model=OvertimeRequest,
    operation_id="approveOvertimeRequest",
)
async def approve_overtime_request(
    id: UUID,
    payload: OvertimeDecision,
    identity: IdentityDep,
    service: OvertimeServiceDep,
) -> OvertimeRequest:
    ensure_can_approve(identity)
    return await service.approve(identity, id, payload, _now())


@router.post(
    "/overtime/requests/{id}/verify",
    response_model=OvertimeRequest,
    operation_id="verifyOvertimeRequest",
)
async def verify_overtime_request(
    id: UUID,
    payload: OvertimeDecision,
    identity: IdentityDep,
    service: OvertimeServiceDep,
) -> OvertimeRequest:
    ensure_can_verify(identity)
    return await service.verify(identity, id, payload, _now())


@router.post(
    "/overtime/requests/{id}/reject",
    response_model=OvertimeRequest,
    operation_id="rejectOvertimeRequest",
)
async def reject_overtime_request(
    id: UUID,
    payload: OvertimeDecision,
    identity: IdentityDep,
    service: OvertimeServiceDep,
) -> OvertimeRequest:
    return await service.reject(identity, id, payload, _now())


@router.post(
    "/overtime/requests/{id}/withdraw",
    response_model=OvertimeRequest,
    operation_id="withdrawOvertimeRequest",
)
async def withdraw_overtime_request(
    id: UUID,
    identity: IdentityDep,
    service: OvertimeServiceDep,
) -> OvertimeRequest:
    return await service.withdraw(identity, id, _now())
