from collections.abc import Mapping, Sequence
from typing import Any, Protocol
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from app.shared.errors import WorkPulseError

_MESSAGE_KEY_FIELDS = (
    "employee_id",
    "run_id",
    "candidate_id",
    "job_id",
    "interview_id",
)


class InvalidEnvelopeError(WorkPulseError):
    status_code = 500
    code = "invalid_event_envelope"

    def __init__(
        self, message: str = "Outbox payload is not a valid v1 event envelope"
    ) -> None:
        super().__init__(message)


def kafka_message_key(envelope: Mapping[str, Any]) -> str:
    data = envelope.get("data")
    if not isinstance(data, Mapping):
        raise ValueError("event envelope data must be an object")

    for field in _MESSAGE_KEY_FIELDS:
        value = data.get(field)
        if value is not None and value != "":
            return str(value)

    raise ValueError(
        "event envelope data must carry employee_id, run_id, candidate_id, "
        "job_id or interview_id (Kafka key)"
    )


class EventEnvelope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(pattern=r"^evt_.+$")
    event_type: str = Field(pattern=r"^[a-z0-9_]+\.[a-z0-9_]+$")
    version: int = Field(ge=1)
    tenant_id: UUID
    actor_id: UUID
    occurred_at: AwareDatetime
    data: dict[str, Any]

    @field_validator("data")
    @classmethod
    def _data_must_carry_a_message_key(cls, data: dict[str, Any]) -> dict[str, Any]:
        try:
            kafka_message_key({"data": data})
        except ValueError as exc:
            raise ValueError(str(exc)) from None
        return data


class EventOutbox(Protocol):
    async def append(self, envelope: dict[str, Any]) -> None: ...

    async def append_many(self, envelopes: Sequence[dict[str, Any]]) -> None: ...
