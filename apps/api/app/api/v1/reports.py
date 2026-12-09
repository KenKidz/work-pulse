from typing import Annotated

from fastapi import APIRouter, Query

from app.dependencies import IdentityDep, ReportsServiceDep
from app.domains.reports.schemas import (
    AttendanceReport,
    HeadcountReport,
    LeaveReport,
    LeaveReportParams,
    OvertimeReport,
    ReportQueryParams,
)

router = APIRouter()


@router.get(
    "/reports/overtime",
    response_model=OvertimeReport,
    operation_id="getOvertimeReport",
)
async def get_overtime_report(
    identity: IdentityDep,
    service: ReportsServiceDep,
    params: Annotated[ReportQueryParams, Query()],
) -> OvertimeReport:
    return await service.overtime(identity, params)


@router.get(
    "/reports/attendance",
    response_model=AttendanceReport,
    operation_id="getAttendanceReport",
)
async def get_attendance_report(
    identity: IdentityDep,
    service: ReportsServiceDep,
    params: Annotated[ReportQueryParams, Query()],
) -> AttendanceReport:
    return await service.attendance(identity, params)


@router.get(
    "/reports/leave",
    response_model=LeaveReport,
    operation_id="getLeaveReport",
)
async def get_leave_report(
    identity: IdentityDep,
    service: ReportsServiceDep,
    params: Annotated[LeaveReportParams, Query()],
) -> LeaveReport:
    return await service.leave(identity, params)


@router.get(
    "/reports/headcount",
    response_model=HeadcountReport,
    operation_id="getHeadcountReport",
)
async def get_headcount_report(
    identity: IdentityDep,
    service: ReportsServiceDep,
    params: Annotated[ReportQueryParams, Query()],
) -> HeadcountReport:
    return await service.headcount(identity, params)
