from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class GpuHeartbeatIn(BaseModel):
    device_id: str = Field(min_length=1, max_length=128)
    node_name: str = Field(min_length=1, max_length=255)
    worker_name: str = Field(min_length=1, max_length=255)
    total_memory_mb: int = Field(gt=0)
    capabilities: dict[str, Any] = Field(default_factory=dict)


class GpuStatusIn(BaseModel):
    status: Literal["online", "draining", "offline"]


class GpuResourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    device_id: str
    node_name: str
    worker_name: str
    total_memory_mb: int
    capabilities: dict[str, Any]
    status: str
    last_seen_at: datetime
    active_job_id: str | None = None
    active_org_id: int | None = None
    active_workload_type: str | None = None
    lease_expires_at: datetime | None = None


class ComputeQuotaIn(BaseModel):
    concurrent_analyses: int = Field(ge=1, le=1000)
    concurrent_training_jobs: int = Field(ge=1, le=100)
    gpu_minutes_per_day: int = Field(ge=1)
    gpu_minutes_per_month: int = Field(ge=1)
    storage_bytes: int = Field(ge=1)
    export_volume_per_month: int = Field(ge=1)
    api_requests_per_minute: int = Field(ge=1)
    scheduling_weight: float = Field(gt=0, le=100)


class ComputeQuotaOut(ComputeQuotaIn):
    org_id: int
    source: Literal["default", "organization"]
    updated_at: datetime | None = None


class ComputeUsageOut(BaseModel):
    org_id: int
    organization_name: str | None = None
    active_analyses: int
    active_training_jobs: int
    analyses_this_month: int
    media_processed_this_month: int
    gpu_minutes_today: float
    gpu_minutes_this_month: float
    training_minutes_this_month: float
    storage_bytes: int
    exports_this_month: int
    api_requests_this_minute: int
    api_requests_this_month: int
    queued_requests: int
    quota: ComputeQuotaOut


class ComputeOverviewOut(BaseModel):
    resources: list[GpuResourceOut]
    usage: list[ComputeUsageOut]
    queue_by_workload: dict[str, int]
    active_leases: int
    page: int
    page_size: int
    total_organizations: int
