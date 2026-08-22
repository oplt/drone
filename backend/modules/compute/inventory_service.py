from __future__ import annotations

from datetime import UTC, datetime
from typing import cast

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.compute.metrics import gpu_active_leases, gpu_resources
from backend.modules.compute.models import GpuLease, GpuResource
from backend.modules.compute.policy import WORKLOAD_PRIORITIES


async def register_gpu_resource(
    db: AsyncSession,
    *,
    device_id: str,
    node_name: str,
    worker_name: str,
    total_memory_mb: int,
    capabilities: dict,
) -> GpuResource:
    now = datetime.now(UTC)
    resource = await db.scalar(
        select(GpuResource)
        .where(GpuResource.node_name == node_name, GpuResource.device_id == device_id)
        .with_for_update()
    )
    if resource is None:
        resource = GpuResource(
            device_id=device_id,
            node_name=node_name,
            worker_name=worker_name,
            total_memory_mb=total_memory_mb,
            capabilities=capabilities,
            status="online",
            last_seen_at=now,
        )
        db.add(resource)
    else:
        resource.worker_name = worker_name
        resource.total_memory_mb = total_memory_mb
        resource.capabilities = capabilities
        resource.last_seen_at = now
        if resource.status == "offline":
            resource.status = "online"
    await db.flush()
    return cast(GpuResource, resource)


async def refresh_compute_metrics(db: AsyncSession) -> None:
    for status in ("online", "draining", "offline"):
        count = await db.scalar(
            select(func.count()).select_from(GpuResource).where(GpuResource.status == status)
        )
        gpu_resources.labels(status=status).set(int(count or 0))
    for workload in WORKLOAD_PRIORITIES:
        count = await db.scalar(
            select(func.count())
            .select_from(GpuLease)
            .where(GpuLease.released_at.is_(None), GpuLease.workload_type == workload)
        )
        gpu_active_leases.labels(workload_type=workload).set(int(count or 0))
