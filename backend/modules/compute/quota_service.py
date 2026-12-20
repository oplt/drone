from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.errors.api import DomainApiError
from backend.core.rate_limit import enforce_rate_limit
from backend.modules.compute.config import compute_settings
from backend.modules.compute.metrics import compute_quota_denials
from backend.modules.compute.models import (
    ComputeUsageEvent,
    GpuLease,
    OrganizationComputeQuota,
)
from backend.modules.compute.schemas import ComputeQuotaOut, ComputeUsageOut


class ComputeQuotaExceeded(DomainApiError):
    def __init__(self, dimension: str, *, retry_after_seconds: int) -> None:
        self.dimension = dimension
        code = f"COMPUTE_QUOTA_{dimension.upper()}_EXCEEDED"
        self.retry_after_seconds = retry_after_seconds
        super().__init__(
            status_code=429,
            code=code,
            message=f"Organization {dimension.replace('_', ' ')} quota exceeded",
            fields={"dimension": dimension, "retry_after_seconds": retry_after_seconds},
            retryable=True,
        )


def _day_start(now: datetime) -> datetime:
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def _month_start(now: datetime) -> datetime:
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _seconds_until_next_day(now: datetime) -> int:
    return max(1, int((_day_start(now) + timedelta(days=1) - now).total_seconds()))


@dataclass(frozen=True)
class QuotaValues:
    concurrent_analyses: int
    concurrent_training_jobs: int
    gpu_minutes_per_day: int
    gpu_minutes_per_month: int
    storage_bytes: int
    export_volume_per_month: int
    api_requests_per_minute: int
    scheduling_weight: float
    source: str
    updated_at: datetime | None

    def output(self, org_id: int) -> ComputeQuotaOut:
        return ComputeQuotaOut(org_id=org_id, **self.__dict__)


async def get_quota(db: AsyncSession, org_id: int) -> QuotaValues:
    row = await db.get(OrganizationComputeQuota, org_id)
    if row is not None:
        return QuotaValues(
            concurrent_analyses=row.concurrent_analyses,
            concurrent_training_jobs=row.concurrent_training_jobs,
            gpu_minutes_per_day=row.gpu_minutes_per_day,
            gpu_minutes_per_month=row.gpu_minutes_per_month,
            storage_bytes=row.storage_bytes,
            export_volume_per_month=row.export_volume_per_month,
            api_requests_per_minute=row.api_requests_per_minute,
            scheduling_weight=row.scheduling_weight,
            source="organization",
            updated_at=row.updated_at,
        )
    return QuotaValues(
        concurrent_analyses=compute_settings.default_concurrent_analyses,
        concurrent_training_jobs=compute_settings.default_concurrent_training_jobs,
        gpu_minutes_per_day=compute_settings.default_gpu_minutes_per_day,
        gpu_minutes_per_month=compute_settings.default_gpu_minutes_per_month,
        storage_bytes=compute_settings.default_storage_bytes,
        export_volume_per_month=compute_settings.default_export_volume_per_month,
        api_requests_per_minute=compute_settings.default_api_requests_per_minute,
        scheduling_weight=1.0,
        source="default",
        updated_at=None,
    )


async def _gpu_seconds_since(
    db: AsyncSession, org_id: int, start: datetime, now: datetime
) -> float:
    rows = (
        await db.execute(
            select(GpuLease.acquired_at, GpuLease.released_at).where(
                GpuLease.org_id == org_id,
                GpuLease.acquired_at < now,
                (GpuLease.released_at.is_(None) | (GpuLease.released_at > start)),
            )
        )
    ).all()
    total = 0.0
    for acquired_at, released_at in rows:
        acquired = acquired_at if acquired_at.tzinfo else acquired_at.replace(tzinfo=UTC)
        if released_at is None:
            released = now
        else:
            released = released_at if released_at.tzinfo else released_at.replace(tzinfo=UTC)
        total += max(0.0, (min(released, now) - max(acquired, start)).total_seconds())
    return total


async def active_workload_counts(db: AsyncSession, org_id: int) -> tuple[int, int]:
    rows = (
        await db.execute(
            select(GpuLease.workload_type, func.count())
            .where(GpuLease.org_id == org_id, GpuLease.released_at.is_(None))
            .group_by(GpuLease.workload_type)
        )
    ).all()
    counts = {str(workload): int(count) for workload, count in rows}
    return counts.get("inference", 0) + counts.get("segmentation", 0), counts.get("training", 0)


async def assert_gpu_quota(db: AsyncSession, org_id: int, workload_type: str) -> None:
    now = datetime.now(UTC)
    quota = await get_quota(db, org_id)
    analyses, training = await active_workload_counts(db, org_id)
    dimension = None
    retry_after = compute_settings.gpu_retry_after_seconds
    if workload_type == "training" and training >= quota.concurrent_training_jobs:
        dimension = "concurrent_training"
    elif workload_type != "training" and analyses >= quota.concurrent_analyses:
        dimension = "concurrent_analyses"
    elif (
        await _gpu_seconds_since(db, org_id, _day_start(now), now) >= quota.gpu_minutes_per_day * 60
    ):
        dimension = "gpu_minutes_day"
        retry_after = _seconds_until_next_day(now)
    elif (
        await _gpu_seconds_since(db, org_id, _month_start(now), now)
        >= quota.gpu_minutes_per_month * 60
    ):
        dimension = "gpu_minutes_month"
        retry_after = _seconds_until_next_day(now)
    if dimension:
        compute_quota_denials.labels(dimension=dimension, workload_type=workload_type).inc()
        raise ComputeQuotaExceeded(dimension, retry_after_seconds=retry_after)


async def record_usage(
    db: AsyncSession,
    *,
    org_id: int,
    dimension: str,
    amount: float,
    idempotency_key: str,
    job_id: str | None = None,
    metadata: dict | None = None,
    occurred_at: datetime | None = None,
) -> ComputeUsageEvent:
    existing = await db.scalar(
        select(ComputeUsageEvent).where(ComputeUsageEvent.idempotency_key == idempotency_key)
    )
    if existing is not None:
        return cast(ComputeUsageEvent, existing)
    event = ComputeUsageEvent(
        org_id=org_id,
        dimension=dimension,
        amount=max(0.0, amount),
        idempotency_key=idempotency_key,
        job_id=job_id,
        metadata_json=metadata or {},
        occurred_at=occurred_at or datetime.now(UTC),
    )
    db.add(event)
    await db.flush()
    return event


async def usage_snapshot(db: AsyncSession, org_id: int) -> ComputeUsageOut:
    from backend.modules.compute.usage_read_service import usage_snapshots

    return (await usage_snapshots(db, [org_id]))[0]


async def assert_usage_quota(
    db: AsyncSession, *, org_id: int, dimension: str, projected_amount: float
) -> None:
    snapshot = await usage_snapshot(db, org_id)
    limits = {
        "storage_bytes": snapshot.quota.storage_bytes,
        "export_count": snapshot.quota.export_volume_per_month,
        "api_request": snapshot.quota.api_requests_per_minute,
    }
    current = {
        "storage_bytes": snapshot.storage_bytes,
        "export_count": snapshot.exports_this_month,
        "api_request": snapshot.api_requests_this_minute,
    }
    if dimension not in limits:
        raise ValueError(f"Unsupported quota dimension: {dimension}")
    if current[dimension] + projected_amount > limits[dimension]:
        compute_quota_denials.labels(dimension=dimension, workload_type="non_gpu").inc()
        raise ComputeQuotaExceeded(dimension, retry_after_seconds=60)


async def assert_concurrent_analysis_quota(db: AsyncSession, org_id: int) -> None:
    from backend.modules.agriculture.models import AgricultureAnalysisRun, AgricultureFlight

    quota = await get_quota(db, org_id)
    active = int(
        await db.scalar(
            select(func.count())
            .select_from(AgricultureAnalysisRun)
            .join(AgricultureFlight, AgricultureFlight.id == AgricultureAnalysisRun.flight_id)
            .where(
                AgricultureFlight.org_id == org_id,
                AgricultureAnalysisRun.status.in_(("queued", "waiting_dependency", "running")),
            )
        )
        or 0
    )
    if active >= quota.concurrent_analyses:
        compute_quota_denials.labels(
            dimension="concurrent_analyses", workload_type="inference"
        ).inc()
        raise ComputeQuotaExceeded(
            "concurrent_analyses",
            retry_after_seconds=compute_settings.gpu_retry_after_seconds,
        )


async def enforce_metered_api_quota(
    db: AsyncSession, *, org_id: int, operation: str, job_id: str | None = None
) -> None:
    quota = await get_quota(db, org_id)
    await enforce_rate_limit(
        key=f"compute-api:{org_id}",
        limit=quota.api_requests_per_minute,
        window_seconds=60,
    )
    await record_usage(
        db,
        org_id=org_id,
        dimension="api_request",
        amount=1,
        idempotency_key=f"api:{org_id}:{operation}:{uuid4()}",
        job_id=job_id,
        metadata={"operation": operation},
    )
