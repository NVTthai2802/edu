"""Authenticated Realtime WebSocket Gateway (Chat, Medical Alerts, Notifications)."""
from collections import defaultdict
import json
from typing import Any
import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.core.security import decode_jwt_token
from app.db.session import get_session_factory
from app.modules.iam.models import User

ws_router = APIRouter(tags=["Realtime WebSocket"])


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[uuid.UUID, set[WebSocket]] = defaultdict(set)

    async def connect(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[user_id].add(websocket)

    def disconnect(self, user_id: uuid.UUID, websocket: WebSocket) -> None:
        conns = self._connections.get(user_id)
        if conns and websocket in conns:
            conns.discard(websocket)
        if conns is not None and len(conns) == 0:
            self._connections.pop(user_id, None)

    async def broadcast_to_users(
        self, user_ids: list[uuid.UUID], event: dict[str, Any]
    ) -> int:
        payload = json.dumps(event, default=str, ensure_ascii=False)
        sent = 0
        for uid in set(user_ids):
            for ws in list(self._connections.get(uid, set())):
                try:
                    await ws.send_text(payload)
                    sent += 1
                except Exception:
                    self.disconnect(uid, ws)
        return sent


ws_manager = ConnectionManager()


async def broadcast_to_users(user_ids: list[uuid.UUID], event: dict[str, Any]) -> int:
    return await ws_manager.broadcast_to_users(user_ids, event)


@ws_router.websocket("/ws/v1/realtime")
async def realtime_ws(websocket: WebSocket, token: str | None = None):
    if not token:
        await websocket.close(code=4401)
        return
    try:
        payload = decode_jwt_token(token)
        user_id = uuid.UUID(str(payload["sub"]))
    except Exception:
        await websocket.close(code=4401)
        return

    # Verify user exists & active
    factory = get_session_factory()
    async with factory() as db:
        user = (
            await db.execute(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
        ).scalar_one_or_none()
        if user is None or not user.is_active:
            await websocket.close(code=4403)
            return

    await ws_manager.connect(user_id, websocket)
    await websocket.send_text(json.dumps({"type": "connected", "user_id": str(user_id)}))
    try:
        while True:
            raw = await websocket.receive_text()
            if raw == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        ws_manager.disconnect(user_id, websocket)
    except Exception:
        ws_manager.disconnect(user_id, websocket)
