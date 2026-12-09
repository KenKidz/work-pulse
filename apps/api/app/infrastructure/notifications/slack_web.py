from functools import partial
from typing import Protocol

import anyio
from slack_sdk import WebClient

from app.domains.notifications.exceptions import NotConfiguredError
from app.domains.notifications.models import RenderedMessage
from app.domains.notifications.schemas import Recipient
from app.infrastructure.notifications.errors import provider_error
from app.shared.circuit_breaker import CircuitBreaker, CircuitOpenError


class SlackClient(Protocol):
    def chat_postMessage(self, *, channel: str, text: str) -> object: ...


class _SlackSdkClient:
    def __init__(self, token: str) -> None:
        self._client = WebClient(token=token)

    def chat_postMessage(self, *, channel: str, text: str) -> object:
        return self._client.chat_postMessage(channel=channel, text=text)


class SlackWebSender:
    def __init__(
        self,
        *,
        bot_token: str | None,
        channel_id: str | None,
        client: SlackClient | None = None,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        self._bot_token = bot_token.strip() if bot_token else None
        self._channel_id = channel_id.strip() if channel_id else None
        self._client = client
        self._breaker = breaker or CircuitBreaker.from_settings("slack")

    async def send(self, *, recipient: Recipient, message: RenderedMessage) -> None:
        token = self._bot_token
        channel = self._channel_id
        if not token or not channel:
            raise NotConfiguredError()
        client = self._client if self._client is not None else _SlackSdkClient(token)

        text = f"{message.subject}\n\n{message.body}"
        try:
            await self._breaker.call(
                lambda: anyio.to_thread.run_sync(
                    partial(client.chat_postMessage, channel=channel, text=text)
                )
            )
        except CircuitOpenError:
            raise
        except Exception as exc:
            raise provider_error(
                exc,
                sensitive=(
                    token,
                    recipient.display_name,
                    recipient.account_address,
                    message.subject,
                    message.body,
                ),
            ) from exc
