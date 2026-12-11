from __future__ import annotations

from datetime import datetime, timedelta, timezone
import secrets
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.models import AuditLog, AuthSession, User

from backend.app.core.config import Settings
from backend.app.core.security import create_token, decode_token, hash_secret, token_digest, verify_secret
from backend.app.repositories.auth import AuthRepository

_dummy_hash: str | None = None


class AuthService:
    def __init__(self, db: Session, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.repo = AuthRepository(db)

    def register(self, email: str, display_name: str, password: str) -> User:
        normalized = email.strip().casefold()
        if self.repo.user_by_email(normalized):
            raise HTTPException(status.HTTP_409_CONFLICT, "email_already_registered")
        user = User(email=email.strip(), email_normalized=normalized, display_name=display_name.strip(), password_hash=hash_secret(password))
        self.db.add(user)
        try:
            self.db.flush()
            self.db.add(AuditLog(actor_user_id=user.id, action="auth.register", resource_type="user", resource_id=str(user.id)))
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise HTTPException(status.HTTP_409_CONFLICT, "email_already_registered") from exc
        self.db.refresh(user)
        return user

    def authenticate(self, email: str, password: str) -> User:
        global _dummy_hash
        user = self.repo.user_by_email(email.strip().casefold())
        if user is None:
            if _dummy_hash is None:
                _dummy_hash = hash_secret(secrets.token_urlsafe(32))
            verify_secret(password, _dummy_hash)
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_credentials", headers={"WWW-Authenticate": "Bearer"})
        if not user.is_active or not verify_secret(password, user.password_hash):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_credentials", headers={"WWW-Authenticate": "Bearer"})
        return user

    def issue_session(self, user: User) -> tuple[AuthSession, str, str, str, int]:
        now = datetime.now(timezone.utc)
        session_id = uuid4()
        refresh_jti = secrets.token_urlsafe(32)
        csrf_token = secrets.token_urlsafe(32)
        refresh_expiry = now + timedelta(days=self.settings.refresh_token_ttl_days)
        session = AuthSession(
            id=session_id, user_id=user.id, refresh_jti_hash=token_digest(refresh_jti),
            csrf_token_hash=token_digest(csrf_token), created_at=now, expires_at=refresh_expiry,
        )
        access, _, _ = create_token(self.settings, subject=user.id, session_id=session_id, token_type="access", expires_delta=timedelta(minutes=self.settings.access_token_ttl_minutes), now=now)
        refresh, _, _ = create_token(self.settings, subject=user.id, session_id=session_id, token_type="refresh", expires_delta=timedelta(days=self.settings.refresh_token_ttl_days), jti=refresh_jti, now=now)
        self.db.add(session)
        self.db.add(AuditLog(actor_user_id=user.id, action="auth.login", resource_type="auth_session", resource_id=str(session_id)))
        self.db.commit()
        return session, access, refresh, csrf_token, self.settings.access_token_ttl_minutes * 60

    def rotate_refresh(self, refresh_token: str, csrf_cookie: str | None, csrf_header: str | None):
        from jwt import InvalidTokenError

        if not csrf_cookie or not csrf_header or not secrets.compare_digest(csrf_cookie, csrf_header):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "csrf_validation_failed")
        try:
            claims = decode_token(self.settings, refresh_token, expected_type="refresh")
            session_id, user_id = UUID(claims["sid"]), UUID(claims["sub"])
        except (InvalidTokenError, ValueError, KeyError) as exc:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_refresh_token") from exc
        session = self.repo.session_by_id(session_id)
        now = datetime.now(timezone.utc)
        if session is None or session.user_id != user_id or session.revoked_at is not None or session.expires_at <= now:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_refresh_token")
        if not secrets.compare_digest(session.csrf_token_hash, token_digest(csrf_cookie)):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "csrf_validation_failed")
        old_digest = token_digest(claims["jti"])
        if not secrets.compare_digest(session.refresh_jti_hash, old_digest):
            self.db.execute(update(AuthSession).where(AuthSession.id == session_id, AuthSession.revoked_at.is_(None))
                            .values(revoked_at=now, revoke_reason="refresh_reuse"))
            self.db.commit()
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "refresh_token_reuse_detected")
        user = self.repo.user_by_id(user_id)
        if user is None or not user.is_active:
            session.revoked_at = now
            session.revoke_reason = "user_inactive"
            self.db.commit()
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_refresh_token")
        new_jti = secrets.token_urlsafe(32)
        new_csrf = secrets.token_urlsafe(32)
        expiry = now + timedelta(days=self.settings.refresh_token_ttl_days)
        access, _, _ = create_token(self.settings, subject=user.id, session_id=session.id, token_type="access", expires_delta=timedelta(minutes=self.settings.access_token_ttl_minutes), now=now)
        refresh, _, _ = create_token(self.settings, subject=user.id, session_id=session.id, token_type="refresh", expires_delta=timedelta(days=self.settings.refresh_token_ttl_days), jti=new_jti, now=now)
        result = self.db.execute(
            update(AuthSession)
            .where(AuthSession.id == session_id, AuthSession.refresh_jti_hash == old_digest, AuthSession.revoked_at.is_(None))
            .values(refresh_jti_hash=token_digest(new_jti), csrf_token_hash=token_digest(new_csrf), expires_at=expiry, last_rotated_at=now)
        )
        if result.rowcount != 1:
            self.db.rollback()
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_refresh_token")
        self.db.commit()
        return user, session, access, refresh, new_csrf, self.settings.access_token_ttl_minutes * 60

    def revoke_session(self, session_id: UUID, user_id: UUID, reason: str = "logout") -> None:
        session = self.repo.session_by_id(session_id)
        if session is None or session.user_id != user_id or session.revoked_at is not None:
            return
        session.revoked_at = datetime.now(timezone.utc)
        session.revoke_reason = reason
        self.db.add(AuditLog(actor_user_id=user_id, action=f"auth.{reason}", resource_type="auth_session", resource_id=str(session_id)))
        self.db.commit()

    def change_password(self, user: User, current_password: str, new_password: str) -> None:
        if not verify_secret(current_password, user.password_hash):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "current_password_incorrect")
        user.password_hash = hash_secret(new_password)
        self.repo.revoke_sessions(user.id, datetime.now(timezone.utc), "password_changed")
        self.db.add(AuditLog(actor_user_id=user.id, action="auth.password_changed", resource_type="user", resource_id=str(user.id)))
        self.db.commit()


def get_auth_service(db: Session, settings: Settings) -> AuthService:
    return AuthService(db, settings)
