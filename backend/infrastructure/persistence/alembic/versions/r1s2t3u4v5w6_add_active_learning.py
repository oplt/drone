"""Add active learning, epoch metrics, and release reviews.

Revision ID: r1s2t3u4v5w6
Revises: q0r1s2t3u4v5
"""

import sqlalchemy as sa
from alembic import op

revision = "r1s2t3u4v5w6"
down_revision = "q0r1s2t3u4v5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "vision_active_learning_candidates",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("scope_key", sa.String(80), nullable=False),
        sa.Column("org_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE")),
        sa.Column(
            "source_observation_id",
            sa.String(64),
            sa.ForeignKey("agriculture_observations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_evidence_id",
            sa.String(64),
            sa.ForeignKey("agriculture_observation_evidence.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "source_run_id",
            sa.String(64),
            sa.ForeignKey("agriculture_analysis_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "vision_model_version_id",
            sa.String(36),
            sa.ForeignKey("vision_model_versions.id", ondelete="SET NULL"),
        ),
        sa.Column("model_version", sa.String(160), nullable=False),
        sa.Column("observation_class", sa.String(128), nullable=False),
        sa.Column(
            "field_id", sa.Integer(), sa.ForeignKey("fields.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("reasons", sa.JSON(), nullable=False),
        sa.Column("reason_codes", sa.String(512), nullable=False, server_default="||"),
        sa.Column("signal_snapshot", sa.JSON(), nullable=False),
        sa.Column("evidence_snapshot", sa.JSON(), nullable=False),
        sa.Column("dedupe_fingerprint", sa.String(64), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("review_state", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("dismissal_reason", sa.Text()),
        sa.Column(
            "accepted_dataset_id",
            sa.String(36),
            sa.ForeignKey("vision_datasets.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "accepted_image_id",
            sa.String(36),
            sa.ForeignKey("vision_dataset_images.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "reviewed_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint(
            "review_state IN ('pending', 'accepted', 'dismissed')",
            name="ck_vision_active_learning_review_state",
        ),
        sa.CheckConstraint("score >= 0 AND score <= 1", name="ck_vision_active_learning_score"),
        sa.UniqueConstraint(
            "scope_key",
            "dedupe_fingerprint",
            "model_version",
            name="uq_vision_active_learning_dedupe",
        ),
    )
    for name, columns in (
        ("ix_vision_active_learning_candidates_scope_key", ["scope_key"]),
        ("ix_vision_active_learning_candidates_org_id", ["org_id"]),
        ("ix_vision_active_learning_candidates_source_observation_id", ["source_observation_id"]),
        ("ix_vision_active_learning_candidates_source_evidence_id", ["source_evidence_id"]),
        ("ix_vision_active_learning_candidates_source_run_id", ["source_run_id"]),
        (
            "ix_vision_active_learning_candidates_vision_model_version_id",
            ["vision_model_version_id"],
        ),
        ("ix_vision_active_learning_candidates_model_version", ["model_version"]),
        ("ix_vision_active_learning_candidates_observation_class", ["observation_class"]),
        ("ix_vision_active_learning_candidates_field_id", ["field_id"]),
        ("ix_vision_active_learning_candidates_accepted_dataset_id", ["accepted_dataset_id"]),
        ("ix_vision_active_learning_queue", ["scope_key", "review_state", "score"]),
        (
            "ix_vision_active_learning_filters",
            ["scope_key", "observation_class", "model_version", "created_at"],
        ),
    ):
        op.create_index(name, "vision_active_learning_candidates", columns)

    op.create_table(
        "vision_training_epoch_metrics",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "training_run_id",
            sa.String(36),
            sa.ForeignKey("vision_training_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("epoch", sa.Integer(), nullable=False),
        sa.Column("train_loss", sa.Float()),
        sa.Column("val_loss", sa.Float()),
        sa.Column("precision", sa.Float()),
        sa.Column("recall", sa.Float()),
        sa.Column("map50", sa.Float()),
        sa.Column("map50_95", sa.Float()),
        sa.Column("epoch_duration_seconds", sa.Float()),
        sa.Column("learning_rate", sa.Float()),
        sa.Column("gpu_utilization", sa.Float()),
        sa.Column("gpu_memory_mb", sa.Float()),
        sa.Column("raw_metrics", sa.JSON(), nullable=False),
        sa.Column(
            "recorded_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint("attempt > 0", name="ck_vision_epoch_metric_attempt_positive"),
        sa.CheckConstraint("epoch > 0", name="ck_vision_epoch_metric_epoch_positive"),
        sa.UniqueConstraint(
            "training_run_id", "attempt", "epoch", name="uq_vision_training_epoch_metric"
        ),
    )
    op.create_index(
        "ix_vision_training_epoch_metrics_training_run_id",
        "vision_training_epoch_metrics",
        ["training_run_id"],
    )

    op.create_table(
        "vision_model_release_reviews",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "model_version_id",
            sa.String(36),
            sa.ForeignKey("vision_model_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("approved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("leakage_reviewed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column(
            "reviewed_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")
        ),
        sa.Column(
            "reviewed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("model_version_id", name="uq_vision_model_release_review"),
    )
    op.create_index(
        "ix_vision_model_release_reviews_model_version_id",
        "vision_model_release_reviews",
        ["model_version_id"],
    )


def downgrade() -> None:
    op.drop_table("vision_model_release_reviews")
    op.drop_table("vision_training_epoch_metrics")
    op.drop_table("vision_active_learning_candidates")
