"""Add GPU inventory, leases, fair-share requests, and organization quotas.

Revision ID: s2t3u4v5w6x7
Revises: r1s2t3u4v5w6
"""

import sqlalchemy as sa
from alembic import op

revision = "s2t3u4v5w6x7"
down_revision = "r1s2t3u4v5w6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "compute_gpu_resources",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("device_id", sa.String(128), nullable=False),
        sa.Column("node_name", sa.String(255), nullable=False),
        sa.Column("worker_name", sa.String(255), nullable=False),
        sa.Column("total_memory_mb", sa.Integer(), nullable=False),
        sa.Column("capabilities", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="online"),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "status IN ('online', 'draining', 'offline')", name="ck_compute_gpu_resource_status"
        ),
        sa.CheckConstraint("total_memory_mb > 0", name="ck_compute_gpu_memory_positive"),
        sa.UniqueConstraint("node_name", "device_id", name="uq_compute_gpu_node_device"),
    )
    op.create_index(
        "ix_compute_gpu_schedulable", "compute_gpu_resources", ["status", "last_seen_at"]
    )

    op.create_table(
        "compute_gpu_lease_requests",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("job_id", sa.String(128), nullable=False),
        sa.Column(
            "org_id",
            sa.Integer(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("workload_type", sa.String(24), nullable=False),
        sa.Column("node_name", sa.String(255), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("requested_memory_mb", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("state", sa.String(24), nullable=False, server_default="queued"),
        sa.Column("block_reason", sa.String(80)),
        sa.Column("lease_id", sa.String(36)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "workload_type IN ('training', 'inference', 'segmentation')",
            name="ck_compute_gpu_request_workload",
        ),
        sa.CheckConstraint(
            "state IN ('queued', 'acquired', 'blocked_quota', 'cancelled')",
            name="ck_compute_gpu_request_state",
        ),
        sa.CheckConstraint(
            "requested_memory_mb >= 0", name="ck_compute_gpu_request_memory_nonnegative"
        ),
        sa.UniqueConstraint("job_id", "workload_type", name="uq_compute_gpu_request_job"),
    )
    op.create_index(
        "ix_compute_gpu_request_queue",
        "compute_gpu_lease_requests",
        ["state", "priority", "created_at"],
    )
    op.create_index(
        "ix_compute_gpu_request_org_state", "compute_gpu_lease_requests", ["org_id", "state"]
    )

    op.create_table(
        "compute_gpu_leases",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "request_id",
            sa.String(36),
            sa.ForeignKey("compute_gpu_lease_requests.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "resource_id",
            sa.String(36),
            sa.ForeignKey("compute_gpu_resources.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("job_id", sa.String(128), nullable=False),
        sa.Column(
            "org_id",
            sa.Integer(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("workload_type", sa.String(24), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("lease_owner", sa.String(255), nullable=False),
        sa.Column("acquired_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("released_at", sa.DateTime(timezone=True)),
        sa.Column("release_reason", sa.String(64)),
        sa.CheckConstraint(
            "workload_type IN ('training', 'inference', 'segmentation')",
            name="ck_compute_gpu_lease_workload",
        ),
        sa.CheckConstraint("expires_at > acquired_at", name="ck_compute_gpu_lease_expiry_order"),
    )
    op.create_index(
        "ix_compute_gpu_lease_expiry", "compute_gpu_leases", ["released_at", "expires_at"]
    )
    op.create_index(
        "ix_compute_gpu_lease_org_acquired", "compute_gpu_leases", ["org_id", "acquired_at"]
    )
    op.create_index(
        "uq_compute_gpu_active_resource",
        "compute_gpu_leases",
        ["resource_id"],
        unique=True,
        postgresql_where=sa.text("released_at IS NULL"),
        sqlite_where=sa.text("released_at IS NULL"),
    )
    op.create_index(
        "uq_compute_gpu_active_job",
        "compute_gpu_leases",
        ["job_id", "workload_type"],
        unique=True,
        postgresql_where=sa.text("released_at IS NULL"),
        sqlite_where=sa.text("released_at IS NULL"),
    )

    op.create_table(
        "organization_compute_quotas",
        sa.Column(
            "org_id",
            sa.Integer(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("concurrent_analyses", sa.Integer(), nullable=False),
        sa.Column("concurrent_training_jobs", sa.Integer(), nullable=False),
        sa.Column("gpu_minutes_per_day", sa.Integer(), nullable=False),
        sa.Column("gpu_minutes_per_month", sa.Integer(), nullable=False),
        sa.Column("storage_bytes", sa.BigInteger(), nullable=False),
        sa.Column("export_volume_per_month", sa.Integer(), nullable=False),
        sa.Column("api_requests_per_minute", sa.Integer(), nullable=False),
        sa.Column("scheduling_weight", sa.Float(), nullable=False, server_default="1"),
        sa.Column(
            "updated_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("scheduling_weight > 0", name="ck_compute_quota_weight_positive"),
        sa.CheckConstraint(
            "concurrent_analyses > 0 AND concurrent_training_jobs > 0 "
            "AND gpu_minutes_per_day > 0 AND gpu_minutes_per_month > 0 "
            "AND storage_bytes > 0 AND export_volume_per_month > 0 "
            "AND api_requests_per_minute > 0",
            name="ck_compute_quota_limits_positive",
        ),
    )

    op.create_table(
        "compute_usage_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "org_id",
            sa.Integer(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("dimension", sa.String(32), nullable=False),
        sa.Column("amount", sa.Float(), nullable=False),
        sa.Column("job_id", sa.String(128)),
        sa.Column("idempotency_key", sa.String(255), nullable=False, unique=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount >= 0", name="ck_compute_usage_amount_nonnegative"),
        sa.CheckConstraint(
            "dimension IN ('gpu_seconds', 'storage_bytes', 'export_count', 'api_request')",
            name="ck_compute_usage_dimension",
        ),
    )
    op.create_index(
        "ix_compute_usage_org_dimension_time",
        "compute_usage_events",
        ["org_id", "dimension", "occurred_at"],
    )

    op.create_table(
        "compute_gpu_lease_audit",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("lease_id", sa.String(36)),
        sa.Column("request_id", sa.String(36)),
        sa.Column("resource_id", sa.String(36)),
        sa.Column("job_id", sa.String(128), nullable=False),
        sa.Column(
            "org_id",
            sa.Integer(),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column("reason_code", sa.String(80)),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index(
        "ix_compute_gpu_audit_job_time", "compute_gpu_lease_audit", ["job_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_table("compute_gpu_lease_audit")
    op.drop_table("compute_usage_events")
    op.drop_table("organization_compute_quotas")
    op.drop_table("compute_gpu_leases")
    op.drop_table("compute_gpu_lease_requests")
    op.drop_table("compute_gpu_resources")
