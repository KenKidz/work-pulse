from collections.abc import Sequence
from typing import Any


class RecordingEventOutbox:
    def __init__(self, *, error: Exception | None = None) -> None:
        self.envelopes: list[dict[str, Any]] = []
        self.error = error

    async def append(self, envelope: dict[str, Any]) -> None:
        await self.append_many([envelope])

    async def append_many(self, envelopes: Sequence[dict[str, Any]]) -> None:
        self.envelopes.extend(envelopes)
        if self.error is not None:
            raise self.error
