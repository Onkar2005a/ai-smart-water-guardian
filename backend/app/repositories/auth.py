from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from database.models import AuthSession, Role, SiteMembership, User, UserRole


class AuthRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def user_by_email(self, normalized_email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email_normalized == normalized_email))

    def user_by_id(self, user_id: UUID) -> User | None:
        return self.db.get(User, user_id)

    def session_by_id(self, session_id: UUID) -> AuthSession | None:
        return self.db.get(AuthSession, session_id)

    def global_role_codes(self, user_id: UUID) -> list[str]:
        return list(self.db.scalars(select(Role.code).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == user_id)))

    def site_ids(self, user_id: UUID) -> list[UUID]:
        return list(self.db.scalars(select(SiteMembership.site_id).where(SiteMembership.user_id == user_id)))

    def site_roles(self, user_id: UUID) -> list[dict[str, UUID | str]]:
        rows = self.db.execute(
            select(SiteMembership.site_id, Role.code)
            .join(Role, Role.id == SiteMembership.role_id)
            .where(SiteMembership.user_id == user_id)
            .order_by(SiteMembership.site_id)
        ).all()
        return [{"site_id": site_id, "role_code": role_code} for site_id, role_code in rows]

    def revoke_sessions(self, user_id: UUID, now, reason: str) -> None:
        self.db.execute(update(AuthSession).where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None)).values(revoked_at=now, revoke_reason=reason))
