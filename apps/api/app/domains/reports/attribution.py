from collections.abc import Sequence
from datetime import date

from app.domains.reports.schemas import (
    UNKNOWN_SENIORITY_BAND,
    AssignmentRow,
)


def _anniversary(start: date, years: int) -> date:
    try:
        return start.replace(year=start.year + years)
    except ValueError:
        return start.replace(year=start.year + years, day=28)


def seniority_band(hired_at: date | None, at: date | None) -> str:
    if hired_at is None or at is None:
        return UNKNOWN_SENIORITY_BAND
    if at >= _anniversary(hired_at, 5):
        return "5y_plus"
    if at >= _anniversary(hired_at, 3):
        return "3_5y"
    if at >= _anniversary(hired_at, 1):
        return "1_3y"
    return "lt_1y"


def resolve_ordered_assignment(
    assignments: Sequence[AssignmentRow], fact_date: date
) -> AssignmentRow | None:
    covering: AssignmentRow | None = None
    for assignment in assignments:
        if assignment.effective_from <= fact_date:
            covering = assignment
        else:
            break
    if covering is None and assignments:
        return assignments[0]
    return covering


__all__ = [
    "resolve_ordered_assignment",
    "seniority_band",
]
