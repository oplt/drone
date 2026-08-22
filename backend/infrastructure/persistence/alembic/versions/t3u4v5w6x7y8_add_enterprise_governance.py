"""Add canonical operational audit events and tenant-scope agent runs.

Revision ID: t3u4v5w6x7y8
Revises: s2t3u4v5w6x7
"""

import sqlalchemy as sa
from alembic import op

revision = "t3u4v5w6x7y8"
down_revision = "s2t3u4v5w6x7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agent_runs", sa.Column("org_id", sa.Integer(), nullable=True))
    op.add_column("agent_runs", sa.Column("user_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_agent_runs_org_id", "agent_runs", "organizations", ["org_id"], ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_agent_runs_user_id", "agent_runs", "users", ["user_id"], ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_agent_runs_org_id", "agent_runs", ["org_id"])
    op.create_index("ix_agent_runs_user_id", "agent_runs", ["user_id"])
    op.create_index("idx_agent_runs_org_created", "agent_runs", ["org_id", "created_at"])
    op.execute(
        "UPDATE agent_runs AS ar SET org_id = mr.org_id, user_id = mr.user_id "
        "FROM mission_runtimes AS mr WHERE ar.mission_runtime_id = mr.id"
    )

    op.create_table(
        "operational_audit_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "org_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="SET NULL")
        ),
        sa.Column(
            "actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")
        ),
        sa.Column("action", sa.String(96), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(128)),
        sa.Column("outcome", sa.String(16), nullable=False, server_default="success"),
        sa.Column("source", sa.String(48), nullable=False, server_default="platform"),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column(
            "occurred_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "outcome IN ('success', 'failure', 'denied')",
            name="ck_operational_audit_outcome",
        ),
    )
    op.create_index(
        "ix_operational_audit_org_time", "operational_audit_events", ["org_id", "occurred_at"]
    )
    op.create_index(
        "ix_operational_audit_actor_time",
        "operational_audit_events",
        ["actor_user_id", "occurred_at"],
    )
    op.create_index(
        "ix_operational_audit_resource_time",
        "operational_audit_events",
        ["resource_type", "resource_id", "occurred_at"],
    )
    op.create_index(
        "ix_operational_audit_action_time",
        "operational_audit_events",
        ["action", "occurred_at"],
    )


def downgrade() -> None:
    op.drop_table("operational_audit_events")
    op.drop_index("idx_agent_runs_org_created", table_name="agent_runs")
    op.drop_index("ix_agent_runs_user_id", table_name="agent_runs")
    op.drop_index("ix_agent_runs_org_id", table_name="agent_runs")
    op.drop_constraint("fk_agent_runs_user_id", "agent_runs", type_="foreignkey")
    op.drop_constraint("fk_agent_runs_org_id", "agent_runs", type_="foreignkey")
    op.drop_column("agent_runs", "user_id")
    op.drop_column("agent_runs", "org_id")
