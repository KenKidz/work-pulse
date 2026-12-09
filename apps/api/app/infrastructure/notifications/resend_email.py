from functools import partial
from typing import Any, Protocol, cast
from uuid import UUID

import anyio
import resend

from app.domains.notifications.exceptions import NotConfiguredError
from app.domains.notifications.models import RenderedMessage
from app.domains.notifications.schemas import Recipient
from app.infrastructure.notifications.errors import provider_error
from app.shared.circuit_breaker import CircuitBreaker, CircuitOpenError


class ResendClient(Protocol):
    def send(
        self, params: dict[str, Any], options: dict[str, Any] | None = None
    ) -> object: ...


class _ResendSdkClient:
    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

    def send(
        self, params: dict[str, Any], options: dict[str, Any] | None = None
    ) -> object:
        resend.api_key = self._api_key
        return resend.Emails.send(cast(Any, params), cast(Any, options))


class ResendEmailSender:
    def __init__(
        self,
        *,
        api_key: str | None,
        from_address: str | None,
        client: ResendClient | None = None,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        self._api_key = api_key.strip() if api_key else None
        self._from_address = from_address.strip() if from_address else None
        self._client = client
        self._breaker = breaker or CircuitBreaker.from_settings("resend")

    async def send(
        self,
        *,
        recipient: Recipient,
        message: RenderedMessage,
        idempotency_key: UUID,
    ) -> None:
        api_key = self._api_key
        from_address = self._from_address
        if not api_key or not from_address:
            raise NotConfiguredError()
        client = self._client if self._client is not None else _ResendSdkClient(api_key)

        params = {
            "from": from_address,
            "to": [recipient.account_address],
            "subject": message.subject,
            "text": message.body,
        }
        options = {"idempotency_key": str(idempotency_key)}
        try:
            await self._breaker.call(
                lambda: anyio.to_thread.run_sync(partial(client.send, params, options))
            )
        except CircuitOpenError:
            raise
        except Exception as exc:
            raise provider_error(
                exc,
                sensitive=(
                    api_key,
                    from_address,
                    recipient.account_address,
                    recipient.display_name,
                    message.subject,
                    message.body,
                ),
            ) from exc
