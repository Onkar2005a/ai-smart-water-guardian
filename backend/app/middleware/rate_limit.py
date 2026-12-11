from __future__ import annotations

import asyncio
import json
import math
import time
from collections import defaultdict, deque

from starlette.types import ASGIApp, Message, Receive, Scope, Send


class RateLimitMiddleware:
    """Small per-process sliding-window limiter that runs before route dependencies."""

    WINDOW_SECONDS = 60.0

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self._requests: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    @staticmethod
    def _bucket(scope: Scope) -> tuple[str, int] | None:
        if scope.get("type") != "http" or scope.get("method") != "POST":
            return None
        path = scope.get("path", "")
        if path in {"/api/v1/auth/register", "/api/v1/auth/login", "/api/v1/auth/refresh", "/api/v1/auth/password"}:
            return "auth", 5
        if (path == "/api/v1/devices/heartbeat" or path.endswith("/readings:batch")
                or (path.startswith("/api/v1/devices/commands/") and path.endswith("/acknowledgement"))):
            return "device", 120
        return None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        bucket = self._bucket(scope)
        if bucket is None:
            await self.app(scope, receive, send)
            return
        category, limit = bucket
        client = scope.get("client")
        address = client[0] if client else "unknown"
        key = (category, address)
        now = time.monotonic()
        async with self._lock:
            entries = self._requests[key]
            while entries and now - entries[0] >= self.WINDOW_SECONDS:
                entries.popleft()
            if len(entries) >= limit:
                retry_after = max(1, math.ceil(self.WINDOW_SECONDS - (now - entries[0])))
            else:
                entries.append(now)
                retry_after = 0
            if len(self._requests) > 10_000:
                stale = [item for item, times in self._requests.items() if not times or now - times[-1] >= self.WINDOW_SECONDS]
                for item in stale:
                    self._requests.pop(item, None)
        if retry_after:
            request_id = scope.get("state", {}).get("request_id", "unknown")
            body = json.dumps({"error": {"code": "RATE_LIMIT_EXCEEDED", "message": "Too many requests; retry after the rate limit window.",
                                          "request_id": request_id, "details": []}}).encode()
            headers = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()),
                       (b"retry-after", str(retry_after).encode())]
            await send({"type": "http.response.start", "status": 429, "headers": headers})
            await send({"type": "http.response.body", "body": body})
            return
        await self.app(scope, receive, send)
