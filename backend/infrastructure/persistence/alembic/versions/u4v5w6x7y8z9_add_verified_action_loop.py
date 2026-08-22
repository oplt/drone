"""Add governed action lifecycle, agent tool policy, and evaluation datasets.

Revision ID: u4v5w6x7y8z9
Revises: t3u4v5w6x7y8
"""

import sqlalchemy as sa
from alembic import op

revision = "u4v5w6x7y8z9"
down_revision = "t3u4v5w6x7y8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("agent_runs", sa.Column("prompt_snapshot", sa.Text()))
    op.add_column("agent_runs", sa.Column("input_snapshot", sa.JSON()))

    op.create_table(
        "governed_actions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="SET NULL")),
        sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("domain", sa.String(32), nullable=False),
        sa.Column("subject_type", sa.String(64), nullable=False),
        sa.Column("subject_id", sa.String(128), nullable=False),
        sa.Column("action_kind", sa.String(96), nullable=False),
        sa.Column("state", sa.String(24), nullable=False, server_default="pending_approval"),
        sa.Column("recommendation", sa.JSON(), nullable=False),
        sa.Column("observation_refs", sa.JSON(), nullable=False),
        sa.Column("evidence_refs", sa.JSON(), nullable=False),
        sa.Column("model_version", sa.String(160)),
        sa.Column("uncertainty", sa.JSON(), nullable=False),
        sa.Column("operational_rule", sa.JSON(), nullable=False),
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="medium"),
        sa.Column("requires_approval", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("payload_checksum", sa.String(64), nullable=False),
        sa.Column("approved_checksum", sa.String(64)),
        sa.Column(
            "created_by_agent_run_id",
            sa.Integer(),
            sa.ForeignKey("agent_runs.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "created_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")
        ),
        sa.Column(
            "reviewed_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")
        ),
        sa.Column("review_reason", sa.Text()),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("execution_result", sa.JSON(), nullable=False),
        sa.Column("execution_idempotency_key", sa.String(160), unique=True),
        sa.Column("executed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "domain IN ('agriculture', 'property_patrol', 'warehouse', 'agent')",
            name="ck_governed_action_domain",
        ),
        sa.CheckConstraint(
            "state IN ('observed', 'recommended', 'pending_approval', 'approved', "
            "'rejected', 'executing', 'succeeded', 'failed', 'denied', 'cancelled')",
            name="ck_governed_action_state",
        ),
        sa.CheckConstraint(
            "risk_level IN ('low', 'medium', 'high', 'critical')", name="ck_governed_action_risk"
        ),
    )
    op.create_index(
        "ix_governed_action_org_state_time", "governed_actions", ["org_id", "state", "created_at"]
    )
    op.create_index(
        "ix_governed_action_subject", "governed_actions", ["domain", "subject_type", "subject_id"]
    )
    for column in (
        "org_id",
        "owner_user_id",
        "domain",
        "action_kind",
        "state",
        "created_by_agent_run_id",
        "created_by_user_id",
        "reviewed_by_user_id",
    ):
        op.create_index(f"ix_governed_actions_{column}", "governed_actions", [column])

    op.create_table(
        "governed_action_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "action_id", sa.String(36), sa.ForeignKey("governed_actions.id", ondelete="CASCADE")
        ),
        sa.Column("org_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="SET NULL")),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("from_state", sa.String(24)),
        sa.Column("to_state", sa.String(24), nullable=False),
        sa.Column("reason", sa.Text()),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index(
        "ix_governed_action_event_action_time",
        "governed_action_events",
        ["action_id", "created_at"],
    )
    for column in ("action_id", "org_id", "actor_user_id"):
        op.create_index(f"ix_governed_action_events_{column}", "governed_action_events", [column])

    op.create_table(
        "agent_tool_calls",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "action_id",
            sa.String(36),
            sa.ForeignKey("governed_actions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("org_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="SET NULL")),
        sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column(
            "requested_by_agent_run_id",
            sa.Integer(),
            sa.ForeignKey("agent_runs.id", ondelete="SET NULL"),
        ),
        sa.Column("tool_name", sa.String(96), nullable=False),
        sa.Column("arguments_json", sa.JSON(), nullable=False),
        sa.Column("arguments_checksum", sa.String(64), nullable=False),
        sa.Column("policy_mode", sa.String(32), nullable=False),
        sa.Column("policy_reason", sa.String(256), nullable=False),
        sa.Column("risk_level", sa.String(16), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending_approval"),
        sa.Column(
            "approved_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")
        ),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.Column("execution_output", sa.JSON(), nullable=False),
        sa.Column("execution_error", sa.Text()),
        sa.Column(
            "outbox_event_id", sa.Integer(), sa.ForeignKey("outbox_events.id", ondelete="SET NULL")
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "status IN ('pending_approval', 'approved', 'denied', 'executing', "
            "'succeeded', 'failed')",
            name="ck_agent_tool_call_status",
        ),
        sa.UniqueConstraint("action_id", name="uq_agent_tool_call_action"),
    )
    op.create_index(
        "ix_agent_tool_call_org_status_time", "agent_tool_calls", ["org_id", "status", "created_at"]
    )
    for column in (
        "org_id",
        "owner_user_id",
        "requested_by_agent_run_id",
        "tool_name",
        "status",
        "approved_by_user_id",
        "outbox_event_id",
    ):
        op.create_index(f"ix_agent_tool_calls_{column}", "agent_tool_calls", [column])

    op.create_table(
        "agent_evaluation_datasets",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("org_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="SET NULL")),
        sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("description", sa.Text()),
        sa.Column("status", sa.String(24), nullable=False, server_default="draft"),
        sa.Column("production_profile_id", sa.String(128)),
        sa.Column("candidate_profile_id", sa.String(128)),
        sa.Column(
            "created_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")
        ),
        sa.Column("frozen_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'frozen', 'archived')", name="ck_agent_eval_dataset_status"
        ),
        sa.UniqueConstraint("org_id", "name", "version", name="uq_agent_eval_org_name_version"),
    )
    for column in ("org_id", "owner_user_id", "created_by_user_id"):
        op.create_index(
            f"ix_agent_evaluation_datasets_{column}", "agent_evaluation_datasets", [column]
        )

    op.create_table(
        "agent_evaluation_items",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "dataset_id",
            sa.String(36),
            sa.ForeignKey("agent_evaluation_datasets.id", ondelete="CASCADE"),
        ),
        sa.Column("agent_run_id", sa.Integer(), sa.ForeignKey("agent_runs.id", ondelete="CASCADE")),
        sa.Column("org_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="SET NULL")),
        sa.Column("variant", sa.String(16), nullable=False),
        sa.Column("review_status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("human_score", sa.Float()),
        sa.Column("correction", sa.JSON(), nullable=False),
        sa.Column("policy_violation", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("execution_result", sa.JSON(), nullable=False),
        sa.Column("reviewer_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("review_note", sa.Text()),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "variant IN ('production', 'candidate')", name="ck_agent_eval_item_variant"
        ),
        sa.CheckConstraint(
            "review_status IN ('pending', 'reviewed')", name="ck_agent_eval_item_review_status"
        ),
        sa.CheckConstraint(
            "human_score IS NULL OR (human_score >= 1 AND human_score <= 5)",
            name="ck_agent_eval_item_score",
        ),
        sa.UniqueConstraint("dataset_id", "agent_run_id", name="uq_agent_eval_dataset_run"),
    )
    op.create_index(
        "ix_agent_eval_item_queue", "agent_evaluation_items", ["review_status", "created_at"]
    )
    for column in ("dataset_id", "agent_run_id", "org_id", "review_status", "reviewer_user_id"):
        op.create_index(f"ix_agent_evaluation_items_{column}", "agent_evaluation_items", [column])


def downgrade() -> None:
    op.drop_table("agent_evaluation_items")
    op.drop_table("agent_evaluation_datasets")
    op.drop_table("agent_tool_calls")
    op.drop_table("governed_action_events")
    op.drop_table("governed_actions")
    op.drop_column("agent_runs", "input_snapshot")
    op.drop_column("agent_runs", "prompt_snapshot")
