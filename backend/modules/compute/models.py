from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.database.base import Base


def new_uuid() -> str:
    return str(uuid4())


class GpuResource(Base):
    __tablename__ = "compute_gpu_resources"
    __table_args__ = (
        UniqueConstraint("node_name", "device_id", name="uq_compute_gpu_node_device"),
        CheckConstraint(
            "status IN ('online', 'draining', 'offline')",
            name="ck_compute_gpu_resource_status",
        ),
        CheckConstraint("total_memory_mb > 0", name="ck_compute_gpu_memory_positive"),
        Index("ix_compute_gpu_schedulable", "status", "last_seen_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    device_id: Mapped[str] = mapped_column(String(128), nullable=False)
    node_name: Mapped[str] = mapped_column(String(255), nullable=False)
    worker_name: Mapped[str] = mapped_column(String(255), nullable=False)
    total_memory_mb: Mapped[int] = mapped_column(Integer, nullable=False)
    capabilities: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="online")
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    leases: Mapped[list[GpuLease]] = relationship(back_populates="resource")


class GpuLeaseRequest(Base):
    __tablename__ = "compute_gpu_lease_requests"
    __table_args__ = (
        UniqueConstraint("job_id", "workload_type", name="uq_compute_gpu_request_job"),
        CheckConstraint(
            "workload_type IN ('training', 'inference', 'segmentation')",
            name="ck_compute_gpu_request_workload",
        ),
        CheckConstraint(
            "state IN ('queued', 'acquired', 'blocked_quota', 'cancelled')",
            name="ck_compute_gpu_request_state",
        ),
        CheckConstraint(
            "requested_memory_mb >= 0", name="ck_compute_gpu_request_memory_nonnegative"
        ),
        Index(
            "ix_compute_gpu_request_queue",
            "state",
            "priority",
            "created_at",
        ),
        Index("ix_compute_gpu_request_org_state", "org_id", "state"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    job_id: Mapped[str] = mapped_column(String(128), nullable=False)
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    workload_type: Mapped[str] = mapped_column(String(24), nullable=False)
    node_name: Mapped[str] = mapped_column(String(255), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    requested_memory_mb: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    state: Mapped[str] = mapped_column(String(24), nullable=False, default="queued")
    block_reason: Mapped[str | None] = mapped_column(String(80))
    lease_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class GpuLease(Base):
    __tablename__ = "compute_gpu_leases"
    __table_args__ = (
        CheckConstraint(
            "workload_type IN ('training', 'inference', 'segmentation')",
            name="ck_compute_gpu_lease_workload",
        ),
        CheckConstraint("expires_at > acquired_at", name="ck_compute_gpu_lease_expiry_order"),
        Index("ix_compute_gpu_lease_expiry", "released_at", "expires_at"),
        Index("ix_compute_gpu_lease_org_acquired", "org_id", "acquired_at"),
        Index(
            "uq_compute_gpu_active_resource",
            "resource_id",
            unique=True,
            postgresql_where=text("released_at IS NULL"),
            sqlite_where=text("released_at IS NULL"),
        ),
        Index(
            "uq_compute_gpu_active_job",
            "job_id",
            "workload_type",
            unique=True,
            postgresql_where=text("released_at IS NULL"),
            sqlite_where=text("released_at IS NULL"),
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    request_id: Mapped[str] = mapped_column(
        ForeignKey("compute_gpu_lease_requests.id", ondelete="RESTRICT"), nullable=False
    )
    resource_id: Mapped[str] = mapped_column(
        ForeignKey("compute_gpu_resources.id", ondelete="RESTRICT"), nullable=False
    )
    job_id: Mapped[str] = mapped_column(String(128), nullable=False)
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    workload_type: Mapped[str] = mapped_column(String(24), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    lease_owner: Mapped[str] = mapped_column(String(255), nullable=False)
    acquired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    heartbeat_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    release_reason: Mapped[str | None] = mapped_column(String(64))

    resource: Mapped[GpuResource] = relationship(back_populates="leases")


class OrganizationComputeQuota(Base):
    __tablename__ = "organization_compute_quotas"
    __table_args__ = (
        CheckConstraint("scheduling_weight > 0", name="ck_compute_quota_weight_positive"),
        CheckConstraint(
            "concurrent_analyses > 0 AND concurrent_training_jobs > 0 "
            "AND gpu_minutes_per_day > 0 AND gpu_minutes_per_month > 0 "
            "AND storage_bytes > 0 AND export_volume_per_month > 0 "
            "AND api_requests_per_minute > 0",
            name="ck_compute_quota_limits_positive",
        ),
    )

    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True
    )
    concurrent_analyses: Mapped[int] = mapped_column(Integer, nullable=False)
    concurrent_training_jobs: Mapped[int] = mapped_column(Integer, nullable=False)
    gpu_minutes_per_day: Mapped[int] = mapped_column(Integer, nullable=False)
    gpu_minutes_per_month: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    export_volume_per_month: Mapped[int] = mapped_column(Integer, nullable=False)
    api_requests_per_minute: Mapped[int] = mapped_column(Integer, nullable=False)
    scheduling_weight: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    updated_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class ComputeUsageEvent(Base):
    __tablename__ = "compute_usage_events"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="ck_compute_usage_amount_nonnegative"),
        CheckConstraint(
            "dimension IN ('gpu_seconds', 'storage_bytes', 'export_count', 'api_request')",
            name="ck_compute_usage_dimension",
        ),
        Index("ix_compute_usage_org_dimension_time", "org_id", "dimension", "occurred_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    dimension: Mapped[str] = mapped_column(String(32), nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    job_id: Mapped[str | None] = mapped_column(String(128))
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class GpuLeaseAudit(Base):
    __tablename__ = "compute_gpu_lease_audit"
    __table_args__ = (Index("ix_compute_gpu_audit_job_time", "job_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    lease_id: Mapped[str | None] = mapped_column(String(36))
    request_id: Mapped[str | None] = mapped_column(String(36))
    resource_id: Mapped[str | None] = mapped_column(String(36))
    job_id: Mapped[str] = mapped_column(String(128), nullable=False)
    org_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    reason_code: Mapped[str | None] = mapped_column(String(80))
    details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
