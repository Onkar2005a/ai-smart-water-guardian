"""Treatment recommendations, sessions and auditable simulation state transitions."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mssql
revision='f8014a7d2001'
down_revision='c6043e1b497f'
branch_labels=None
depends_on=None

def upgrade():
    op.create_table('treatment_profiles',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('site_id', sa.Uuid(), nullable=False),
    sa.Column('version', sa.String(length=64), nullable=False),
    sa.Column('reviewed_by_user_id', sa.Uuid(), nullable=False),
    sa.Column('policy_json', sa.NVARCHAR(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("TODATETIMEOFFSET(SYSUTCDATETIME(), '+00:00')"), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("TODATETIMEOFFSET(SYSUTCDATETIME(), '+00:00')"), nullable=False),
    sa.ForeignKeyConstraint(['reviewed_by_user_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['site_id'], ['sites.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('id', 'site_id', name='uq_treatment_profile_site'),
    sa.UniqueConstraint('site_id', 'version', name='uq_treatment_profile_version')
    )
    op.create_table('treatment_sessions',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('site_id', sa.Uuid(), nullable=False),
    sa.Column('profile_id', sa.Uuid(), nullable=True),
    sa.Column('input_batch_id', sa.Uuid(), nullable=True),
    sa.Column('initiated_by_user_id', sa.Uuid(), nullable=False),
    sa.Column('request_key', sa.Uuid(), nullable=False),
    sa.Column('request_hash', sa.String(length=64), nullable=False),
    sa.Column('mode', sa.String(length=16), nullable=False),
    sa.Column('scenario', sa.String(length=32), nullable=True),
    sa.Column('state', sa.String(length=40), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('is_terminal', sa.Boolean(), nullable=False),
    sa.Column('snapshot_json', sa.NVARCHAR(), nullable=False),
    sa.Column('decision_json', sa.NVARCHAR(), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text("TODATETIMEOFFSET(SYSUTCDATETIME(), '+00:00')"), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text("TODATETIMEOFFSET(SYSUTCDATETIME(), '+00:00')"), nullable=False),
    sa.CheckConstraint("(mode='simulation' AND input_batch_id IS NULL AND scenario IS NOT NULL) OR (mode='observation' AND scenario IS NULL)", name='ck_treatment_simulation_isolation'),
    sa.CheckConstraint("mode IN ('observation','simulation')", name='ck_treatment_mode'),
    sa.CheckConstraint("state IN ('idle','monitoring','assessment','treatment_recommended','awaiting_authorization','treatment_simulated','post_treatment_verification','completed','fault','emergency_stop')", name='ck_treatment_state'),
    sa.CheckConstraint('version >= 0', name='ck_treatment_version'),
    sa.ForeignKeyConstraint(['initiated_by_user_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['input_batch_id', 'site_id'], ['reading_batches.id', 'reading_batches.site_id'], name='fk_treatment_input_site'),
    sa.ForeignKeyConstraint(['profile_id', 'site_id'], ['treatment_profiles.id', 'treatment_profiles.site_id'], name='fk_treatment_profile_site'),
    sa.ForeignKeyConstraint(['site_id'], ['sites.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('id', 'site_id', name='uq_treatment_session_site'),
    sa.UniqueConstraint('site_id', 'request_key', name='uq_treatment_session_request')
    )
    op.create_index('ix_treatment_site_created', 'treatment_sessions', ['site_id', 'created_at'], unique=False)
    op.create_index('uq_treatment_active_site_mode', 'treatment_sessions', ['site_id', 'mode'], unique=True, mssql_where=sa.text('is_terminal = 0'))
    op.create_table('treatment_transitions',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('session_id', sa.Uuid(), nullable=False),
    sa.Column('site_id', sa.Uuid(), nullable=False),
    sa.Column('sequence', sa.Integer(), nullable=False),
    sa.Column('from_state', sa.String(length=40), nullable=True),
    sa.Column('to_state', sa.String(length=40), nullable=False),
    sa.Column('reason', sa.String(length=1000), nullable=False),
    sa.Column('actor_user_id', sa.Uuid(), nullable=True),
    sa.Column('occurred_at', sa.DateTime(timezone=True), server_default=sa.text("TODATETIMEOFFSET(SYSUTCDATETIME(), '+00:00')"), nullable=False),
    sa.Column('request_key', sa.Uuid(), nullable=False),
    sa.Column('request_hash', sa.String(length=64), nullable=False),
    sa.Column('safety_json', sa.NVARCHAR(), nullable=False),
    sa.ForeignKeyConstraint(['actor_user_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['session_id', 'site_id'], ['treatment_sessions.id', 'treatment_sessions.site_id'], name='fk_treatment_transition_site'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('session_id', 'request_key', name='uq_treatment_transition_request'),
    sa.UniqueConstraint('session_id', 'sequence', name='uq_treatment_transition_sequence')
    )
    op.create_index('ix_treatment_transition_session', 'treatment_transitions', ['site_id', 'session_id', 'sequence'], unique=False)

def downgrade():
    op.drop_table('treatment_transitions')
    op.drop_table('treatment_sessions')
    op.drop_table('treatment_profiles')
