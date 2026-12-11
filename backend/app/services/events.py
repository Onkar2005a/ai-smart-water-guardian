from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import WebSocket


class WebSocketHub:
    def __init__(self) -> None:
        self._subscribers: dict[str, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, site_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._subscribers[site_id].add(websocket)

    async def disconnect(self, site_id: str, websocket: WebSocket) -> None:
        async with self._lock:
            self._subscribers[site_id].discard(websocket)
            if not self._subscribers[site_id]:
                self._subscribers.pop(site_id, None)

    async def publish(self, site_id: str, event: str, data: dict) -> None:
        envelope = {
            "event": event, "event_id": str(uuid4()),
            "occurred_at": datetime.now(timezone.utc).isoformat(),
            "schema_version": "1", "data": data,
        }
        async with self._lock:
            sockets = tuple(self._subscribers.get(site_id, ()))
        for websocket in sockets:
            try:
                await websocket.send_json(envelope)
            except Exception:
                await self.disconnect(site_id, websocket)

    async def close_all(self) -> None:
        async with self._lock:
            sockets = [(site, ws) for site, values in self._subscribers.items() for ws in values]
        for site, websocket in sockets:
            try:
                await websocket.close(code=1001)
            except Exception:
                pass
            await self.disconnect(site, websocket)
