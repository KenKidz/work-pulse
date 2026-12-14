from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from app.domains.realtime.schemas import (
    PresenceRow,
    RealtimeBoardCounts,
    RealtimeBoardSnapshot,
)


def _recount(rows: Mapping[UUID, PresenceRow]) -> RealtimeBoardCounts:
    values = list(rows.values())
    return RealtimeBoardCounts(
        present=sum(row.status == "present" for row in values),
        remote=sum(row.status == "remote" for row in values),
        late=sum(row.late for row in values),
        on_leave=sum(row.status == "on_leave" for row in values),
        absent=sum(row.status == "absent" for row in values),
        checked_out=sum(row.status == "checked_out" for row in values),
    )


@dataclass
class PresenceState:
    workday: date
    rows: dict[UUID, PresenceRow]
    counts: RealtimeBoardCounts

    @classmethod
    def from_snapshot(cls, snapshot: RealtimeBoardSnapshot) -> "PresenceState":
        rows = {row.employee_id: row for row in snapshot.presence}
        return cls(workday=snapshot.date, rows=rows, counts=snapshot.counts)

    def upsert(self, row: PresenceRow) -> PresenceRow:
        existing = self.rows.get(row.employee_id)
        if (
            existing is not None
            and existing.status == "on_leave"
            and row.status != "on_leave"
        ):
            return existing
        self.rows[row.employee_id] = row
        self.counts = _recount(self.rows)
        return row

    def prune_outside(self, allowed: frozenset[UUID]) -> None:
        removed = [
            employee_id for employee_id in self.rows if employee_id not in allowed
        ]
        if not removed:
            return
        for employee_id in removed:
            del self.rows[employee_id]
        self.counts = _recount(self.rows)
