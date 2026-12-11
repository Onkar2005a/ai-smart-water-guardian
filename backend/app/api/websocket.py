from __future__ import annotations

import asyncio
import json
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from backend.app.api.dependencies import Principal, site_role
from backend.app.core.security import decode_token
from database.models import AuthSession, User

router = APIRouter(tags=["realtime"])


def _authorized_identity(websocket: WebSocket, token: str | None, site_id: UUID) -> tuple[UUID, UUID] | None:
    if not token:
        return None
    settings = websocket.app.state.settings
    try:
        claims = decode_token(settings, token, expected_type="access")
        user_id, session_id = UUID(claims["sub"]), UUID(claims["sid"])
    except Exception:
        return None
    db: Session = websocket.app.state.session_factory()
    try:
        session = db.get(AuthSession, session_id)
        user = db.get(User, user_id)
        if session is None or session.revoked_at is not None or session.user_id != user_id or user is None or not user.is_active:
            return None
        principal = Principal(user=user, session_id=session_id)
        if site_role(db, principal, site_id) is None:
            return None
        return user_id, session_id
    finally:
        db.close()


@router.websocket("/ws/v1/facilities/{site_id}")
@router.websocket("/ws/v1/sites/{site_id}")
async def site_events(websocket: WebSocket, site_id: UUID):
    settings = websocket.app.state.settings
    origin = websocket.headers.get("origin")
    if origin and origin not in settings.allowed_origins:
        await websocket.close(code=4403, reason="origin_not_allowed")
        return
    token = websocket.cookies.get(settings.access_cookie_name)
    identity = _authorized_identity(websocket, token, site_id)
    if identity is None:
        await websocket.close(code=4401, reason="authentication_or_site_access_required")
        return
    hub = websocket.app.state.websocket_hub
    await hub.connect(str(site_id), websocket)
    try:
        while True:
            try:
                raw = await asyncio.wait_for(websocket.receive_text(), timeout=15)
                if len(raw.encode("utf-8")) > 4096:
                    await websocket.close(code=1009, reason="message_too_large")
                    break
                message = json.loads(raw)
                if message != {"event": "ping"}:
                    await websocket.close(code=1008, reason="client_messages_not_supported")
                    break
                await websocket.send_json({"event": "pong", "schema_version": "1"})
            except asyncio.TimeoutError:
                # Revalidate token expiry, account state, session revocation and site scope.
                if _authorized_identity(websocket, token, site_id) != identity:
                    await websocket.close(code=4401, reason="authorization_expired")
                    break
    except WebSocketDisconnect:
        pass
    finally:
        await hub.disconnect(str(site_id), websocket)
