from __future__ import annotations

from collections.abc import Generator
from dataclasses import dataclass
from functools import lru_cache
import secrets
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select, event
from sqlalchemy.orm import Session, with_loader_criteria

from backend.app.core.security import decode_token
from database.models import ReadingBatch, AuthSession, Role, SiteMembership, User, UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def _hardware_readings(state):
    """Apply provenance before pagination, latest-sample joins and aggregation."""
    if state.is_select:
        state.statement = state.statement.options(with_loader_criteria(
            ReadingBatch, ReadingBatch.source_kind == "hardware", include_aliases=True
        ))


def get_db(request: Request) -> Generator[Session, None, None]:
    session = request.app.state.session_factory()
    try:
        if request.method == "GET" and request.query_params.get("source_kind") == "hardware":
            event.listen(session, "do_orm_execute", _hardware_readings)
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@dataclass(frozen=True)
class Principal:
    user: User
    session_id: UUID


def get_current_principal(
    request: Request,
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Principal:
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "authentication_required", headers={"WWW-Authenticate": "Bearer"})
    try:
        claims = decode_token(request.app.state.settings, token, expected_type="access")
        user_id, session_id = UUID(claims["sub"]), UUID(claims["sid"])
    except Exception as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_access_token", headers={"WWW-Authenticate": "Bearer"}) from exc
    session = db.get(AuthSession, session_id)
    user = db.get(User, user_id)
    if session is None or session.user_id != user_id or session.revoked_at is not None or user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_access_token", headers={"WWW-Authenticate": "Bearer"})
    return Principal(user=user, session_id=session_id)


def global_roles(db: Session, user_id: UUID) -> set[str]:
    return set(db.scalars(select(Role.code).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == user_id)))


def site_role(db: Session, principal: Principal, site_id: UUID) -> str | None:
    if "admin" in global_roles(db, principal.user.id):
        return "admin"
    return db.scalar(
        select(Role.code)
        .join(SiteMembership, SiteMembership.role_id == Role.id)
        .where(SiteMembership.user_id == principal.user.id, SiteMembership.site_id == site_id,
               Role.code.in_(("owner", "operator", "viewer")))
    )


def require_site_role(db: Session, principal: Principal, site_id: UUID, allowed: set[str]) -> str:
    role = site_role(db, principal, site_id)
    if role is None:
        # A 404 avoids disclosing whether another tenant's site exists.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "site_not_found")
    # Site owners inherit site-scoped operator access. They never enter user_roles
    # and therefore never receive global administrator privileges.
    if role not in {"admin", "owner"} and role not in allowed:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient_site_role")
    return role


def require_admin(principal: Principal, db: Session) -> None:
    if "admin" not in global_roles(db, principal.user.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "administrator_required")


@lru_cache(maxsize=1)
def _device_dummy_hash() -> str:
    from backend.app.core.security import hash_secret
    return hash_secret(secrets.token_urlsafe(32))


def get_device(request: Request, db: Session = Depends(get_db)):
    from backend.app.core.security import verify_secret
    from database.models import Device

    key_id: str | None = request.headers.get("x-device-key-id")
    secret: str | None = request.headers.get("x-device-secret")
    if not key_id or not secret:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "device_authentication_required")
    device = db.scalar(select(Device).where(Device.device_key_id == key_id))
    credential_valid = verify_secret(secret, device.credential_hash if device and device.credential_hash else _device_dummy_hash())
    if device is None or device.status != "active" or not credential_valid:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_device_credentials")
    return device
