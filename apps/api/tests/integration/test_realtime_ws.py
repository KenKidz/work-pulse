from collections.abc import AsyncIterator

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.dependencies import get_realtime_stream_service, get_socket_identity
from app.main import app
from app.shared.identity import Identity, Role
from app.shared.presence import PresenceStreamError
from tests.integration.conftest import identity


def _expect_denied(client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/realtime/board"):
            pytest.fail("a denied upgrade must not yield a session")


def test_upgrade_without_a_session_is_rejected_pre_accept() -> None:
    with TestClient(app) as client:
        _expect_denied(client)


def test_upgrade_with_an_insufficient_role_is_rejected_pre_accept() -> None:
    app.dependency_overrides[get_socket_identity] = lambda: identity(role=Role.EMPLOYEE)
    try:
        with TestClient(app) as client:
            _expect_denied(client)
    finally:
        app.dependency_overrides.pop(get_socket_identity, None)


class _FailingStreamService:
    async def stream(self, _identity: Identity, _now: object) -> AsyncIterator[str]:
        raise PresenceStreamError()
        yield ""  # pragma: no cover


def test_stream_error_closes_socket_cleanly_with_1011() -> None:
    app.dependency_overrides[get_socket_identity] = lambda: identity(role=Role.ADMIN)
    app.dependency_overrides[get_realtime_stream_service] = _FailingStreamService
    try:
        with TestClient(app) as client:
            with client.websocket_connect("/api/v1/realtime/board") as ws:
                with pytest.raises(WebSocketDisconnect) as exc_info:
                    ws.receive_text()
        assert exc_info.value.code == 1011
    finally:
        app.dependency_overrides.pop(get_socket_identity, None)
        app.dependency_overrides.pop(get_realtime_stream_service, None)
