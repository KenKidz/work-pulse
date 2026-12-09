from collections.abc import AsyncIterator
from datetime import date, datetime, timedelta
from typing import Protocol
from uuid import UUID

from app.domains.attendance.service import BoardDetail
from app.domains.realtime.models import PresenceState
from app.domains.realtime.schemas import (
    PresenceRow,
    RealtimeActivityEntry,
    RealtimeBoardCounts,
    RealtimeBoardSnapshot,
    RealtimePresenceUpsertFrame,
    RealtimeSnapshotFrame,
)
from app.shared.identity import Identity
from app.shared.presence import PresenceFact, PresenceStream

SCOPE_REFRESH_INTERVAL = timedelta(seconds=60)
"""At most one lazy scope refresh per connection per event-time window.

Mirrors the client's ~60s snapshot resync: a transferred employee joins the
wall within one refresh, while a burst of out-of-scope facts never costs one
scope query per fact per connection. Measured on the facts' injected
`occurred_at`, never a wall clock.
"""


class AttendanceBoard(Protocol):
    async def board_detail(
        self, identity: Identity, board_date: date, now: datetime
    ) -> BoardDetail: ...

    async def visible_employee_scope(
        self, identity: Identity
    ) -> frozenset[UUID] | None: ...


def _row(fact: PresenceFact) -> PresenceRow:
    return PresenceRow(
        employee_id=fact.employee_id,
        status=fact.status,
        late=fact.late,
        minutes_late=fact.minutes_late,
        since=fact.since,
        attendance_id=fact.attendance_id,
    )


def _in_scope(scope: frozenset[UUID] | None, employee_id: UUID) -> bool:
    return scope is None or employee_id in scope


class RealtimeService:
    def __init__(self, attendance: AttendanceBoard, stream: PresenceStream) -> None:
        self._attendance = attendance
        self._stream = stream

    async def snapshot(
        self, identity: Identity, now: datetime
    ) -> RealtimeBoardSnapshot:
        detail = await self._attendance.board_detail(identity, now.date(), now)
        return RealtimeBoardSnapshot(
            date=detail.date,
            counts=RealtimeBoardCounts.model_validate(
                detail.counts, from_attributes=True
            ),
            presence=[
                PresenceRow.model_validate(row, from_attributes=True)
                for row in detail.rows
            ],
            activity=[
                RealtimeActivityEntry(
                    occurred_at=entry.occurred_at,
                    employee_id=entry.employee_id,
                    action=entry.action.value,
                )
                for entry in detail.activity
            ],
        )

    async def stream(self, identity: Identity, now: datetime) -> AsyncIterator[str]:
        snapshot = await self.snapshot(identity, now)
        state = PresenceState.from_snapshot(snapshot)
        yield RealtimeSnapshotFrame(
            date=snapshot.date,
            counts=snapshot.counts,
            presence=snapshot.presence,
            activity=snapshot.activity,
        ).model_dump_json()

        scope = await self._attendance.visible_employee_scope(identity)
        last_scope_refresh = now
        async for fact in self._stream.subscribe(identity.tenant_id):
            if not _in_scope(scope, fact.employee_id):
                if fact.occurred_at - last_scope_refresh >= SCOPE_REFRESH_INTERVAL:
                    scope = await self._attendance.visible_employee_scope(identity)
                    last_scope_refresh = fact.occurred_at
                if not _in_scope(scope, fact.employee_id):
                    continue

            row = _row(fact)
            if fact.workday != state.workday:
                yield RealtimePresenceUpsertFrame(
                    date=fact.workday,
                    counts=state.counts,
                    row=row,
                    occurred_at=fact.occurred_at,
                    reason=fact.reason,
                ).model_dump_json()
                continue

            row = state.upsert(row)
            yield RealtimePresenceUpsertFrame(
                date=state.workday,
                counts=state.counts,
                row=row,
                occurred_at=fact.occurred_at,
                reason=fact.reason,
            ).model_dump_json()
