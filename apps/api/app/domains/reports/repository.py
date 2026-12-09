from collections.abc import Sequence
from typing import Protocol

from app.domains.reports.schemas import (
    AttendanceAggregateRow,
    HeadcountAggregateRow,
    LeaveAggregateRow,
    OvertimeAggregateRow,
    ReportQuery,
)


class ReportsRepository(Protocol):
    def ensure_ready(self) -> None: ...

    def overtime_aggregates(
        self, query: ReportQuery
    ) -> Sequence[OvertimeAggregateRow]: ...

    def attendance_aggregates(
        self, query: ReportQuery
    ) -> Sequence[AttendanceAggregateRow]: ...

    def leave_aggregates(self, query: ReportQuery) -> Sequence[LeaveAggregateRow]: ...

    def headcount_aggregates(
        self, query: ReportQuery
    ) -> Sequence[HeadcountAggregateRow]: ...


__all__ = ["ReportsRepository"]
