import json
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from fastapi import WebSocket


class BranchConnectionManager:
    """In-process WebSocket hub strictly partitioned by (restaurant_id, branch_id)."""

    def __init__(self) -> None:
        self._channels: dict[tuple[uuid.UUID, uuid.UUID], set[WebSocket]] = defaultdict(set)

    async def connect(
        self,
        websocket: WebSocket,
        *,
        restaurant_id: uuid.UUID,
        branch_id: uuid.UUID,
    ) -> None:
        await websocket.accept()
        self._channels[(restaurant_id, branch_id)].add(websocket)

    def disconnect(
        self,
        websocket: WebSocket,
        *,
        restaurant_id: uuid.UUID,
        branch_id: uuid.UUID,
    ) -> None:
        key = (restaurant_id, branch_id)
        sockets = self._channels.get(key)
        if not sockets:
            return
        sockets.discard(websocket)
        if not sockets:
            self._channels.pop(key, None)

    async def broadcast_event(
        self,
        *,
        restaurant_id: uuid.UUID,
        branch_id: uuid.UUID,
        event: str,
        payload: dict[str, Any],
    ) -> None:
        key = (restaurant_id, branch_id)
        sockets = list(self._channels.get(key, set()))
        if not sockets:
            return
        message = json.dumps(
            {
                "event": event,
                "timestamp": datetime.now(UTC).isoformat(),
                "payload": payload,
            },
            default=str,
        )
        dead: list[WebSocket] = []
        for ws in sockets:
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws, restaurant_id=restaurant_id, branch_id=branch_id)


ws_manager = BranchConnectionManager()
