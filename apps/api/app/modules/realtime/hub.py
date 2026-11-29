from collections import defaultdict
import uuid

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_factory
from app.core.security import decode_access_token
from app.models.collaborative import TableSessionGuest


class RealtimeHub:
    """Tenant-, branch-, and table-session-scoped WebSocket broadcast hub."""

    def __init__(self) -> None:
        self._rooms: dict[str, set[WebSocket]] = defaultdict(set)

    @staticmethod
    def room_key(restaurant_id: uuid.UUID, branch_id: uuid.UUID) -> str:
        return f"tenant:{restaurant_id}:branch:{branch_id}"

    @staticmethod
    def session_room_key(session_id: uuid.UUID) -> str:
        return f"session:{session_id}"

    async def connect(self, room: str, ws: WebSocket) -> None:
        await ws.accept()
        self._rooms[room].add(ws)

    def disconnect(self, room: str, ws: WebSocket) -> None:
        self._rooms[room].discard(ws)
        if not self._rooms[room]:
            self._rooms.pop(room, None)

    async def _send_room(self, room: str, event: str, data: dict) -> None:
        dead: list[WebSocket] = []
        for ws in list(self._rooms.get(room, ())):
            try:
                await ws.send_json({"event": event, "data": data})
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(room, ws)

    async def broadcast(self, restaurant_id: uuid.UUID, branch_id: uuid.UUID, event: str, data: dict) -> None:
        await self._send_room(self.room_key(restaurant_id, branch_id), event, data)

    async def broadcast_session(self, session_id: uuid.UUID, event: str, data: dict) -> None:
        await self._send_room(self.session_room_key(session_id), event, data)


hub = RealtimeHub()
router = APIRouter(tags=["Realtime WebSockets"])


@router.websocket("/ws/branches/{branch_id}")
async def branch_ws(websocket: WebSocket, branch_id: uuid.UUID, token: str):
    try:
        payload = decode_access_token(token)
        rid_raw = payload.get("restaurant_id")
        if not rid_raw:
            await websocket.close(code=1008)
            return
        restaurant_id = uuid.UUID(rid_raw)
    except (jwt.PyJWTError, ValueError):
        await websocket.close(code=1008)
        return

    room = hub.room_key(restaurant_id, branch_id)
    await hub.connect(room, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        hub.disconnect(room, websocket)


@router.websocket("/ws/sessions/{session_id}")
async def session_ws(websocket: WebSocket, session_id: uuid.UUID, guest_token: str):
    async with async_session_factory() as db:
        guest = (
            await db.execute(
                select(TableSessionGuest).where(
                    TableSessionGuest.table_session_id == session_id,
                    TableSessionGuest.guest_token == guest_token,
                )
            )
        ).scalar_one_or_none()
        if not guest:
            await websocket.close(code=1008)
            return

    room = hub.session_room_key(session_id)
    await hub.connect(room, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        hub.disconnect(room, websocket)
