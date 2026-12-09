from typing import Protocol
from uuid import UUID

from app.domains.notifications.models import RenderedMessage
from app.domains.notifications.schemas import Recipient, SubjectFacts


class RecipientDirectory(Protocol):
    async def subject_facts(
        self, tenant_id: UUID, employee_id: UUID
    ) -> SubjectFacts | None: ...

    async def recipient(
        self, tenant_id: UUID, employee_id: UUID
    ) -> Recipient | None: ...

    async def actor_display_name(
        self, tenant_id: UUID, actor_id: UUID
    ) -> str | None: ...


class EmailSender(Protocol):
    async def send(
        self,
        *,
        recipient: Recipient,
        message: RenderedMessage,
        idempotency_key: UUID,
    ) -> None: ...


class SlackSender(Protocol):
    async def send(self, *, recipient: Recipient, message: RenderedMessage) -> None: ...
