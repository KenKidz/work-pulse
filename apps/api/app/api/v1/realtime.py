import asyncio
from collections.abc import AsyncIterator
from contextlib import suppress
from datetime import UTC, datetime

from fastapi import APIRouter, WebSocket
from starlette.websockets import WebSocketDisconnect

from app.dependencies import (
    IdentityDep,
    RealtimeServiceDep,
    RealtimeStreamServiceDep,
    SocketIdentityDep,
)
from app.domains.realtime.policies import ensure_can_read_presence
from app.domains.realtime.schemas import RealtimeBoardSnapshot
from app.shared.errors import ForbiddenError
from app.shared.presence import PresenceStreamError

router = APIRouter()


def _now() -> datetime:
    return datetime.now(UTC)


@router.get(
    "/realtime/board",
    response_model=RealtimeBoardSnapshot,
    operation_id="getRealtimeBoard",
)
async def get_realtime_board(
    identity: IdentityDep,
    service: RealtimeServiceDep,
) -> RealtimeBoardSnapshot:
    return await service.snapshot(identity, _now())


async def _forward_frames(websocket: WebSocket, frames: AsyncIterator[str]) -> None:
    try:
        async for frame in frames:
            await websocket.send_text(frame)
    except PresenceStreamError:
        with suppress(WebSocketDisconnect, RuntimeError):
            await websocket.close(code=1011)


async def _receive_until_disconnect(websocket: WebSocket) -> None:
    while (await websocket.receive())["type"] != "websocket.disconnect":
        continue


@router.websocket("/realtime/board")
async def stream_realtime_board(
    websocket: WebSocket,
    identity: SocketIdentityDep,
    service: RealtimeStreamServiceDep,
) -> None:
    if identity is None:
        await websocket.close()
        return
    try:
        ensure_can_read_presence(identity)
    except ForbiddenError:
        await websocket.close()
        return

    await websocket.accept()
    sender = asyncio.create_task(
        _forward_frames(websocket, service.stream(identity, _now()))
    )
    receiver = asyncio.create_task(_receive_until_disconnect(websocket))
    try:
        await asyncio.wait({sender, receiver}, return_when=asyncio.FIRST_COMPLETED)
    finally:
        sender.cancel()
        receiver.cancel()
        for task in (sender, receiver):
            with suppress(asyncio.CancelledError, WebSocketDisconnect):
                await task
