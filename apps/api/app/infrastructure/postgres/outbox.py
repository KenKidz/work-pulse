from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from uuid_utils.compat import uuid7

from app.infrastructure.postgres.models_outbox import EventOutboxRow
from app.shared.outbox import EventEnvelope, InvalidEnvelopeError


class PostgresEventOutbox:
    def __init__(self, session: AsyncSession, clock: Callable[[], datetime]) -> None:
        self._session = session
        self._clock = clock

    async def append(self, envelope: dict[str, Any]) -> None:
        await self.append_many([envelope])

    async def append_many(self, envelopes: Sequence[dict[str, Any]]) -> None:
        if not envelopes:
            return
        rows: list[EventOutboxRow] = []
        for envelope in envelopes:
            try:
                validated = EventEnvelope.model_validate(envelope)
            except ValidationError:
                raise InvalidEnvelopeError() from None

            rows.append(
                EventOutboxRow(
                    id=uuid7(),
                    event_id=validated.event_id,
                    tenant_id=validated.tenant_id,
                    event_type=validated.event_type,
                    payload=envelope,
                    occurred_at=validated.occurred_at,
                    created_at=self._clock(),
                )
            )
        self._session.add_all(rows)
        await self._session.flush()


class PostgresOutboxRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_unpublished(self, limit: int) -> Sequence[EventOutboxRow]:
        stmt = (
            select(EventOutboxRow)
            .where(EventOutboxRow.published_at.is_(None))
            .order_by(EventOutboxRow.id)
            .limit(limit)
        )
        return (await self._session.execute(stmt)).scalars().all()

    async def mark_published(self, row_id: UUID, at: datetime) -> None:
        await self._session.execute(
            update(EventOutboxRow)
            .where(EventOutboxRow.id == row_id)
            .values(published_at=at, attempts=EventOutboxRow.attempts + 1)
        )

    async def mark_failed(self, row_id: UUID, error: str) -> None:
        await self._session.execute(
            update(EventOutboxRow)
            .where(EventOutboxRow.id == row_id)
            .values(last_error=error, attempts=EventOutboxRow.attempts + 1)
        )
