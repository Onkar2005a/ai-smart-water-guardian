"""Add site-scoped ownership and reviewed industrial provisioning requests.

Revision ID: c6043e1b497f
Revises: e4f8c4a2d1b7
Create Date: 2026-12-13
"""
from uuid import UUID

from alembic import op
import sqlalchemy as sa


revision = "c6043e1b497f"
down_revision = "e4f8c4a2d1b7"
branch_labels = None
depends_on = None

OWNER_ROLE_ID = UUID("c6043e1b-497f-4c6a-9000-000000000001")


def upgrade() -> None:
    op.execute(sa.text("""
        IF NOT EXISTS (SELECT 1 FROM dbo.roles WHERE code = 'owner')
            INSERT INTO dbo.roles (id, code, description)
            VALUES (:role_id, 'owner', 'Site-scoped site owner')
    """).bindparams(sa.bindparam("role_id", OWNER_ROLE_ID, type_=sa.Uuid())))

    op.create_table(
        "site_provisioning_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("requester_user_id", sa.Uuid(), nullable=False),
        sa.Column("site_type", sa.String(length=16), server_default=sa.text("'industrial'"), nullable=False),
        sa.Column("site_name", sa.String(length=160), nullable=False),
        sa.Column("timezone_name", sa.String(length=64), server_default=sa.text("'UTC'"), nullable=False),
        sa.Column("connection_mode", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), server_default=sa.text("'pending'"), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), server_default=sa.text("TODATETIMEOFFSET(SYSUTCDATETIME(), '+00:00')"), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("review_note", sa.String(length=1000), nullable=True),
        sa.Column("approved_site_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("TODATETIMEOFFSET(SYSUTCDATETIME(), '+00:00')"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("TODATETIMEOFFSET(SYSUTCDATETIME(), '+00:00')"), nullable=False),
        sa.CheckConstraint("site_type = 'industrial'", name="ck_site_provisioning_request_industrial_only"),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="ck_site_provisioning_request_status"),
        sa.CheckConstraint("connection_mode IN ('hardware', 'simulation')", name="ck_site_provisioning_request_connection_mode"),
        sa.ForeignKeyConstraint(
            ["requester_user_id"], ["users.id"],
            name="fk_site_provisioning_request_requester_user",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by_user_id"], ["users.id"],
            name="fk_site_provisioning_request_reviewer", ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["approved_site_id"], ["sites.id"],
            name="fk_site_provisioning_request_approved_site", ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="dbo",
    )
    op.create_index(
        "ix_site_provisioning_requests_status_requested",
        "site_provisioning_requests",
        ["status", "requested_at"],
        schema="dbo",
    )
    op.create_index(
        "uq_site_provisioning_pending_requester",
        "site_provisioning_requests",
        ["requester_user_id"],
        unique=True,
        mssql_where=sa.text("status = 'pending'"),
        schema="dbo",
    )

    # Object-level runtime grants are provisioned separately by the authorized
    # database maintenance identity; the migration identity intentionally has no
    # schema CONTROL permission and cannot grant rights to other principals.


def downgrade() -> None:
    bind = op.get_bind()
    in_use = bind.execute(sa.text("""
        SELECT TOP (1) 1
        FROM dbo.site_memberships sm
        JOIN dbo.roles r ON r.id = sm.role_id
        WHERE r.code = 'owner'
    """)).first()
    if in_use:
        raise RuntimeError("Cannot downgrade while site-scoped owner memberships exist")

    op.drop_index("uq_site_provisioning_pending_requester", table_name="site_provisioning_requests", schema="dbo")
    op.drop_index("ix_site_provisioning_requests_status_requested", table_name="site_provisioning_requests", schema="dbo")
    op.drop_table("site_provisioning_requests", schema="dbo")
    op.execute(sa.text("""
        DELETE FROM dbo.roles
        WHERE id = :role_id AND code = 'owner'
          AND NOT EXISTS (SELECT 1 FROM dbo.user_roles ur WHERE ur.role_id = dbo.roles.id)
          AND NOT EXISTS (SELECT 1 FROM dbo.site_memberships sm WHERE sm.role_id = dbo.roles.id)
    """).bindparams(sa.bindparam("role_id", OWNER_ROLE_ID, type_=sa.Uuid())))
