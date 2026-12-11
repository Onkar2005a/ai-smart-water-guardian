from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Any, Literal
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from backend.app.core.config import Settings

_password_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2, hash_len=32, salt_len=16)


def hash_secret(secret: str) -> str:
    return _password_hasher.hash(secret)


def verify_secret(secret: str, encoded_hash: str | None) -> bool:
    if not encoded_hash:
        return False
    try:
        return _password_hasher.verify(encoded_hash, secret)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def token_digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def constant_time_equal(left: str, right: str) -> bool:
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))


def create_token(
    settings: Settings,
    *,
    subject: UUID,
    session_id: UUID,
    token_type: Literal["access", "refresh"],
    expires_delta: timedelta,
    jti: str | None = None,
    now: datetime | None = None,
) -> tuple[str, str, datetime]:
    issued_at = now or datetime.now(timezone.utc)
    expires_at = issued_at + expires_delta
    token_id = jti or secrets.token_urlsafe(32)
    claims: dict[str, Any] = {
        "sub": str(subject), "sid": str(session_id), "jti": token_id, "typ": token_type,
        "iss": settings.jwt_issuer, "aud": settings.jwt_audience,
        "iat": issued_at, "nbf": issued_at, "exp": expires_at,
    }
    encoded = jwt.encode(claims, settings.jwt_secret_key.get_secret_value(), algorithm=settings.jwt_algorithm)
    return encoded, token_id, expires_at


def decode_token(settings: Settings, token: str, *, expected_type: str) -> dict[str, Any]:
    claims = jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        options={"require": ["exp", "iat", "nbf", "iss", "aud", "sub", "sid", "jti", "typ"]},
    )
    if claims.get("typ") != expected_type:
        raise jwt.InvalidTokenError("Wrong token type")
    UUID(claims["sub"])
    UUID(claims["sid"])
    return claims
