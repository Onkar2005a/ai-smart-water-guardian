"""add revocable auth sessions and hashed device credentials

Revision ID: e4f8c4a2d1b7
Revises: d9b272091395
Create Date: 2026-12-11
"""
from alembic import op
import sqlalchemy as sa
from uuid import UUID


revision = "e4f8c4a2d1b7"
down_revision = "d9b272091395"
branch_labels = None
depends_on = None


def upgrade() -> None:
    seeded_roles = [
        (UUID("e4000000-0000-4000-8000-000000000001"), "admin", "Global administrator"),
        (UUID("e4000000-0000-4000-8000-000000000002"), "operator", "Site operator"),
        (UUID("e4000000-0000-4000-8000-000000000003"), "viewer", "Read-only site member"),
    ]
    for role_id, code, description in seeded_roles:
        op.execute(sa.text("""
            IF NOT EXISTS (SELECT 1 FROM dbo.roles WHERE code = :code)
                INSERT INTO dbo.roles (id, code, description) VALUES (:role_id, :code, :description)
        """).bindparams(
            sa.bindparam("role_id", role_id, type_=sa.Uuid()),
            sa.bindparam("code", code, type_=sa.String(64)),
            sa.bindparam("description", description, type_=sa.String(256)),
        ))
    op.add_column("devices", sa.Column("credential_hash", sa.String(length=512), nullable=True))
    op.add_column("devices", sa.Column("credential_issued_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(
        "ck_devices_active_credential_required", "devices",
        "status <> 'active' OR credential_hash IS NOT NULL",
    )
    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("refresh_jti_hash", sa.String(length=64), nullable=False),
        sa.Column("csrf_token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("TODATETIMEOFFSET(SYSUTCDATETIME(), '+00:00')"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_rotated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoke_reason", sa.String(length=64), nullable=True),
        sa.CheckConstraint("expires_at > created_at", name="ck_auth_sessions_expiry"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_auth_sessions_user_expiry", "auth_sessions", ["user_id", "expires_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_auth_sessions_user_expiry", table_name="auth_sessions")
    op.drop_table("auth_sessions")
    op.drop_constraint("ck_devices_active_credential_required", "devices", type_="check")
    op.drop_column("devices", "credential_issued_at")
    op.drop_column("devices", "credential_hash")
    # Remove only migration-owned role rows, and only while they remain unused.
    op.execute(sa.text("""
        DELETE FROM dbo.roles
        WHERE id IN (:admin_id, :operator_id, :viewer_id)
          AND code IN ('admin', 'operator', 'viewer')
          AND NOT EXISTS (SELECT 1 FROM dbo.user_roles ur WHERE ur.role_id = dbo.roles.id)
          AND NOT EXISTS (SELECT 1 FROM dbo.site_memberships sm WHERE sm.role_id = dbo.roles.id)
    """).bindparams(
        sa.bindparam("admin_id", UUID("e4000000-0000-4000-8000-000000000001"), type_=sa.Uuid()),
        sa.bindparam("operator_id", UUID("e4000000-0000-4000-8000-000000000002"), type_=sa.Uuid()),
        sa.bindparam("viewer_id", UUID("e4000000-0000-4000-8000-000000000003"), type_=sa.Uuid()),
    ))
