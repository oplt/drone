"""Add model-assisted annotation proposal persistence.

Revision ID: q0r1s2t3u4v5
Revises: p9q0r1s2t3u4
"""

import sqlalchemy as sa
from alembic import op

revision = "q0r1s2t3u4v5"
down_revision = "p9q0r1s2t3u4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("vision_annotations", sa.Column("proposal_state", sa.String(16)))
    op.add_column("vision_annotations", sa.Column("proposal_model_version_id", sa.String(36)))
    op.add_column("vision_annotations", sa.Column("proposal_model_checksum", sa.String(64)))
    op.add_column(
        "vision_annotations", sa.Column("proposal_generated_at", sa.DateTime(timezone=True))
    )
    op.create_check_constraint(
        "ck_vision_annotation_proposal_state",
        "vision_annotations",
        "proposal_state IS NULL OR proposal_state IN ('proposed', 'accepted', 'edited')",
    )
    op.create_foreign_key(
        "fk_vision_annotation_proposal_model_version",
        "vision_annotations",
        "vision_model_versions",
        ["proposal_model_version_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_vision_annotations_proposal_model_version_id",
        "vision_annotations",
        ["proposal_model_version_id"],
    )
    op.create_table(
        "vision_prelabel_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "image_id",
            sa.String(36),
            sa.ForeignKey("vision_dataset_images.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "model_version_id",
            sa.String(36),
            sa.ForeignKey("vision_model_versions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", sa.String(16), nullable=False, server_default="queued"),
        sa.Column("expected_revision", sa.Integer(), nullable=False),
        sa.Column("confidence_threshold", sa.Float(), nullable=False),
        sa.Column("max_proposals", sa.Integer(), nullable=False),
        sa.Column("proposal_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("task_id", sa.String(64)),
        sa.Column("error", sa.Text()),
        sa.Column(
            "requested_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed')",
            name="ck_vision_prelabel_status",
        ),
        sa.UniqueConstraint(
            "image_id",
            "model_version_id",
            "expected_revision",
            name="uq_vision_prelabel_delivery",
        ),
    )
    op.create_index("ix_vision_prelabel_jobs_image_id", "vision_prelabel_jobs", ["image_id"])
    op.create_index(
        "ix_vision_prelabel_jobs_model_version_id", "vision_prelabel_jobs", ["model_version_id"]
    )
    op.create_index(
        "ix_vision_prelabel_jobs_requested_by_user_id",
        "vision_prelabel_jobs",
        ["requested_by_user_id"],
    )
    op.create_index(
        "ix_vision_prelabel_image_status", "vision_prelabel_jobs", ["image_id", "status"]
    )


def downgrade() -> None:
    op.drop_table("vision_prelabel_jobs")
    op.drop_index(
        "ix_vision_annotations_proposal_model_version_id", table_name="vision_annotations"
    )
    op.drop_constraint(
        "fk_vision_annotation_proposal_model_version",
        "vision_annotations",
        type_="foreignkey",
    )
    op.drop_constraint("ck_vision_annotation_proposal_state", "vision_annotations", type_="check")
    op.drop_column("vision_annotations", "proposal_generated_at")
    op.drop_column("vision_annotations", "proposal_model_checksum")
    op.drop_column("vision_annotations", "proposal_model_version_id")
    op.drop_column("vision_annotations", "proposal_state")
