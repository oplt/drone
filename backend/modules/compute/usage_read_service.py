from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.agriculture.models import (
    AgricultureAnalysisRun,
    AgricultureFlight,
    AgricultureMediaManifest,
)
from backend.modules.agriculture.p5_models import AgricultureExportJob
from backend.modules.agriculture.storage import agriculture_storage
from backend.modules.compute.config import compute_settings
from backend.modules.compute.models import (
    ComputeUsageEvent,
    GpuLease,
    GpuLeaseRequest,
    OrganizationComputeQuota,
)
from backend.modules.compute.quota_service import QuotaValues
from backend.modules.compute.schemas import ComputeUsageOut
from backend.modules.deliverables.models import ExportJob
from backend.modules.platform.organizations.models import Organization
from backend.modules.vision.inference.models import VideoAnalysisJob


def _quota(row: OrganizationComputeQuota | None) -> QuotaValues:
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


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


async def usage_snapshots(db: AsyncSession, org_ids: list[int]) -> list[ComputeUsageOut]:
    if not org_ids:
        return []
    now = datetime.now(UTC)
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month = day.replace(day=1)
    minute = now - timedelta(minutes=1)

    organization_names = {
        int(org_id): str(name)
        for org_id, name in (
            await db.execute(
                select(Organization.id, Organization.name).where(Organization.id.in_(org_ids))
            )
        ).all()
    }
    quotas = {
        item.org_id: item
        for item in await db.scalars(
            select(OrganizationComputeQuota).where(OrganizationComputeQuota.org_id.in_(org_ids))
        )
    }
    leases = list(
        await db.scalars(
            select(GpuLease).where(
                GpuLease.org_id.in_(org_ids),
                GpuLease.acquired_at < now,
                (GpuLease.released_at.is_(None) | (GpuLease.released_at > month)),
            )
        )
    )

    async def grouped_usage(dimension: str, start: datetime) -> dict[int, float]:
        rows = (
            await db.execute(
                select(ComputeUsageEvent.org_id, func.sum(ComputeUsageEvent.amount))
                .where(
                    ComputeUsageEvent.org_id.in_(org_ids),
                    ComputeUsageEvent.dimension == dimension,
                    ComputeUsageEvent.occurred_at >= start,
                )
                .group_by(ComputeUsageEvent.org_id)
            )
        ).all()
        return {int(org_id): float(amount or 0) for org_id, amount in rows}

    gpu_day: dict[int, float] = {}
    gpu_month: dict[int, float] = {}
    training_month: dict[int, float] = {}
    api_minute = await grouped_usage("api_request", minute)
    api_month = await grouped_usage("api_request", month)
    storage_rows = (
        await db.execute(
            select(ComputeUsageEvent.org_id, ComputeUsageEvent.amount)
            .where(
                ComputeUsageEvent.org_id.in_(org_ids),
                ComputeUsageEvent.dimension == "storage_bytes",
            )
            .order_by(ComputeUsageEvent.org_id, ComputeUsageEvent.occurred_at.desc())
        )
    ).all()
    recorded_storage: dict[int, int] = {}
    for org_id, amount in storage_rows:
        recorded_storage.setdefault(int(org_id), int(amount))
    agriculture_export_rows = (
        await db.execute(
            select(AgricultureExportJob.org_id, func.count())
            .where(
                AgricultureExportJob.org_id.in_(org_ids),
                AgricultureExportJob.created_at >= month,
            )
            .group_by(AgricultureExportJob.org_id)
        )
    ).all()
    exports = {int(org_id): int(count) for org_id, count in agriculture_export_rows}
    generic_export_rows = (
        await db.execute(
            select(ExportJob.org_id, func.count())
            .where(ExportJob.org_id.in_(org_ids), ExportJob.created_at >= month)
            .group_by(ExportJob.org_id)
        )
    ).all()
    for org_id, count in generic_export_rows:
        exports[int(org_id)] = exports.get(int(org_id), 0) + int(count)
    analysis_rows = (
        await db.execute(
            select(AgricultureFlight.org_id, func.count(AgricultureAnalysisRun.id))
            .join(AgricultureFlight, AgricultureFlight.id == AgricultureAnalysisRun.flight_id)
            .where(
                AgricultureFlight.org_id.in_(org_ids),
                AgricultureAnalysisRun.created_at >= month,
            )
            .group_by(AgricultureFlight.org_id)
        )
    ).all()
    analyses = {int(org_id): int(count) for org_id, count in analysis_rows}
    video_media_rows = (
        await db.execute(
            select(VideoAnalysisJob.org_id, func.count(func.distinct(VideoAnalysisJob.video_id)))
            .where(
                VideoAnalysisJob.org_id.in_(org_ids),
                VideoAnalysisJob.status == "completed",
                VideoAnalysisJob.finished_at >= month,
            )
            .group_by(VideoAnalysisJob.org_id)
        )
    ).all()
    media_processed = {int(org_id): int(count) for org_id, count in video_media_rows}
    agriculture_media_rows = (
        await db.execute(
            select(AgricultureFlight.org_id, func.count(func.distinct(AgricultureMediaManifest.id)))
            .join(
                AgricultureAnalysisRun,
                AgricultureAnalysisRun.flight_id == AgricultureFlight.id,
            )
            .join(
                AgricultureMediaManifest,
                AgricultureMediaManifest.flight_id == AgricultureFlight.id,
            )
            .where(
                AgricultureFlight.org_id.in_(org_ids),
                AgricultureAnalysisRun.finished_at >= month,
                AgricultureAnalysisRun.status.in_(("completed", "review", "published")),
            )
            .group_by(AgricultureFlight.org_id)
        )
    ).all()
    for org_id, count in agriculture_media_rows:
        media_processed[int(org_id)] = media_processed.get(int(org_id), 0) + int(count)
    queue_rows = (
        await db.execute(
            select(GpuLeaseRequest.org_id, func.count())
            .where(
                GpuLeaseRequest.org_id.in_(org_ids),
                GpuLeaseRequest.state.in_(("queued", "blocked_quota")),
            )
            .group_by(GpuLeaseRequest.org_id)
        )
    ).all()
    queued = {int(org_id): int(count) for org_id, count in queue_rows}

    active_analyses = {org_id: 0 for org_id in org_ids}
    active_training = {org_id: 0 for org_id in org_ids}
    for lease in leases:
        if lease.released_at is None:
            if lease.workload_type == "training":
                active_training[lease.org_id] += 1
            else:
                active_analyses[lease.org_id] += 1
        started = _aware(lease.acquired_at)
        ended = min(_aware(lease.released_at) if lease.released_at else now, now)
        if ended > day:
            gpu_day[lease.org_id] = (
                gpu_day.get(lease.org_id, 0) + (ended - max(started, day)).total_seconds()
            )
        gpu_month[lease.org_id] = (
            gpu_month.get(lease.org_id, 0) + (ended - max(started, month)).total_seconds()
        )
        if lease.workload_type == "training":
            training_month[lease.org_id] = (
                training_month.get(lease.org_id, 0)
                + (ended - max(started, month)).total_seconds()
            )

    result = []
    for org_id in org_ids:
        try:
            storage = int(agriculture_storage.usage_bytes(f"org/{org_id}"))
        except (OSError, RuntimeError, ValueError):
            storage = recorded_storage.get(org_id, 0)
        result.append(
            ComputeUsageOut(
                org_id=org_id,
                organization_name=organization_names.get(org_id),
                active_analyses=active_analyses[org_id],
                active_training_jobs=active_training[org_id],
                analyses_this_month=analyses.get(org_id, 0),
                media_processed_this_month=media_processed.get(org_id, 0),
                gpu_minutes_today=round(gpu_day.get(org_id, 0) / 60, 2),
                gpu_minutes_this_month=round(gpu_month.get(org_id, 0) / 60, 2),
                training_minutes_this_month=round(
                    training_month.get(org_id, 0) / 60, 2
                ),
                storage_bytes=storage,
                exports_this_month=exports.get(org_id, 0),
                api_requests_this_minute=int(api_minute.get(org_id, 0)),
                api_requests_this_month=int(api_month.get(org_id, 0)),
                queued_requests=queued.get(org_id, 0),
                quota=_quota(quotas.get(org_id)).output(org_id),
            )
        )
    return result
