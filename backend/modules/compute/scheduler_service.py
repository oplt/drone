from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import cast

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.compute.config import compute_settings
from backend.modules.compute.metrics import (
    compute_gpu_seconds,
    gpu_lease_events,
    gpu_lease_wait_seconds,
)
from backend.modules.compute.models import (
    ComputeUsageEvent,
    GpuLease,
    GpuLeaseAudit,
    GpuLeaseRequest,
    GpuResource,
    OrganizationComputeQuota,
)
from backend.modules.compute.policy import (
    WORKLOAD_PRIORITIES,
    SchedulingCandidate,
    choose_next_candidate,
    training_capacity_available,
)
from backend.modules.compute.quota_service import (
    ComputeQuotaExceeded,
    assert_gpu_quota,
    record_usage,
)


class GpuCapacityUnavailable(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.retry_after_seconds = compute_settings.gpu_retry_after_seconds
        super().__init__(message)


@dataclass(frozen=True)
class LeaseGrant:
    lease_id: str
    resource_id: str
    device_id: str
    node_name: str
    expires_at: datetime


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _audit(
    db: AsyncSession,
    *,
    request: GpuLeaseRequest,
    event_type: str,
    lease: GpuLease | None = None,
    reason_code: str | None = None,
    details: dict | None = None,
) -> None:
    db.add(
        GpuLeaseAudit(
            lease_id=lease.id if lease else None,
            request_id=request.id,
            resource_id=lease.resource_id if lease else None,
            job_id=request.job_id,
            org_id=request.org_id,
            event_type=event_type,
            reason_code=reason_code,
            details=details or {},
        )
    )
    gpu_lease_events.labels(
        event_type=event_type,
        workload_type=request.workload_type,
        reason_code=reason_code or "none",
    ).inc()


async def _close_lease(db: AsyncSession, lease: GpuLease, *, now: datetime, reason: str) -> None:
    if lease.released_at is not None:
        return
    lease.released_at = now
    lease.release_reason = reason
    request = await db.get(GpuLeaseRequest, lease.request_id)
    if request is not None:
        request.state = "queued" if reason == "expired" else "cancelled"
        request.lease_id = None
        request.block_reason = "LEASE_EXPIRED" if reason == "expired" else None
        _audit(db, request=request, lease=lease, event_type=reason, reason_code=reason.upper())
    seconds = max(0.0, (now - _as_utc(lease.acquired_at)).total_seconds())
    await record_usage(
        db,
        org_id=lease.org_id,
        dimension="gpu_seconds",
        amount=seconds,
        idempotency_key=f"gpu-lease:{lease.id}:usage",
        job_id=lease.job_id,
        metadata={"workload_type": lease.workload_type, "release_reason": reason},
        occurred_at=now,
    )
    compute_gpu_seconds.labels(workload_type=lease.workload_type).inc(seconds)


async def reconcile_compute_state(db: AsyncSession) -> dict[str, int]:
    now = datetime.now(UTC)
    expired = list(
        await db.scalars(
            select(GpuLease)
            .where(GpuLease.released_at.is_(None), GpuLease.expires_at <= now)
            .with_for_update(skip_locked=True)
        )
    )
    for lease in expired:
        await _close_lease(db, lease, now=now, reason="expired")
    stale_before = now - timedelta(seconds=compute_settings.gpu_resource_stale_seconds)
    offline = await db.execute(
        update(GpuResource)
        .where(GpuResource.last_seen_at < stale_before, GpuResource.status == "online")
        .values(status="offline")
    )
    stale_requests = await db.execute(
        update(GpuLeaseRequest)
        .where(
            GpuLeaseRequest.state == "queued",
            GpuLeaseRequest.updated_at
            < now - timedelta(seconds=compute_settings.gpu_request_stale_seconds),
        )
        .values(state="cancelled", block_reason="REQUEST_STALE")
    )
    await db.flush()
    return {
        "expired_leases": len(expired),
        "offline_resources": int(offline.rowcount or 0),
        "cancelled_requests": int(stale_requests.rowcount or 0),
    }


async def _request_row(
    db: AsyncSession,
    *,
    job_id: str,
    org_id: int,
    workload_type: str,
    node_name: str,
    requested_memory_mb: int,
) -> GpuLeaseRequest:
    request = await db.scalar(
        select(GpuLeaseRequest)
        .where(
            GpuLeaseRequest.job_id == job_id,
            GpuLeaseRequest.workload_type == workload_type,
        )
        .with_for_update()
    )
    if request is None:
        request = GpuLeaseRequest(
            job_id=job_id,
            org_id=org_id,
            workload_type=workload_type,
            node_name=node_name,
            priority=WORKLOAD_PRIORITIES[workload_type],
            requested_memory_mb=max(0, requested_memory_mb),
            state="queued",
        )
        db.add(request)
        await db.flush()
        _audit(db, request=request, event_type="requested")
    elif request.org_id != org_id:
        raise PermissionError("GPU request tenant does not match the original job tenant")
    elif request.state != "acquired":
        request.state = "queued"
        request.node_name = node_name
        request.block_reason = None
        request.requested_memory_mb = max(0, requested_memory_mb)
        request.updated_at = datetime.now(UTC)
    return cast(GpuLeaseRequest, request)


async def _ranked_request(db: AsyncSession, node_name: str) -> GpuLeaseRequest | None:
    requests = list(
        await db.scalars(
            select(GpuLeaseRequest)
            .where(GpuLeaseRequest.state == "queued", GpuLeaseRequest.node_name == node_name)
            .order_by(GpuLeaseRequest.created_at)
            .limit(compute_settings.scheduler_batch_size)
            .with_for_update(skip_locked=True)
        )
    )
    if not requests:
        return None
    org_ids = {item.org_id for item in requests}
    active_rows = (
        await db.execute(
            select(GpuLease.org_id, func.count())
            .where(GpuLease.released_at.is_(None), GpuLease.org_id.in_(org_ids))
            .group_by(GpuLease.org_id)
        )
    ).all()
    active = {int(org_id): int(count) for org_id, count in active_rows}
    since = datetime.now(UTC) - timedelta(days=30)
    usage_rows = (
        await db.execute(
            select(ComputeUsageEvent.org_id, func.coalesce(func.sum(ComputeUsageEvent.amount), 0))
            .where(
                ComputeUsageEvent.dimension == "gpu_seconds",
                ComputeUsageEvent.occurred_at >= since,
                ComputeUsageEvent.org_id.in_(org_ids),
            )
            .group_by(ComputeUsageEvent.org_id)
        )
    ).all()
    usage = {int(org_id): float(seconds) for org_id, seconds in usage_rows}
    quota_rows = list(
        await db.scalars(
            select(OrganizationComputeQuota).where(OrganizationComputeQuota.org_id.in_(org_ids))
        )
    )
    weights = {item.org_id: item.scheduling_weight for item in quota_rows}
    by_id = {item.id: item for item in requests}
    selected = choose_next_candidate(
        [
            SchedulingCandidate(
                request_id=item.id,
                org_id=item.org_id,
                workload_type=item.workload_type,
                created_at=_as_utc(item.created_at),
                active_leases=active.get(item.org_id, 0),
                gpu_seconds_30d=usage.get(item.org_id, 0),
                weight=weights.get(item.org_id, 1.0),
            )
            for item in requests
        ]
    )
    return by_id[selected.request_id] if selected else None


async def acquire_gpu_lease(
    db: AsyncSession,
    *,
    job_id: str,
    org_id: int,
    workload_type: str,
    lease_owner: str,
    node_name: str,
    requested_memory_mb: int = 0,
) -> LeaseGrant:
    if workload_type not in WORKLOAD_PRIORITIES:
        raise ValueError(f"Unsupported GPU workload: {workload_type}")
    now = datetime.now(UTC)
    await reconcile_compute_state(db)
    request = await _request_row(
        db,
        job_id=job_id,
        org_id=org_id,
        workload_type=workload_type,
        node_name=node_name,
        requested_memory_mb=requested_memory_mb,
    )
    existing = await db.scalar(
        select(GpuLease).where(
            GpuLease.job_id == job_id,
            GpuLease.workload_type == workload_type,
            GpuLease.released_at.is_(None),
            GpuLease.expires_at > now,
        )
    )
    if existing is not None:
        if existing.lease_owner != lease_owner:
            raise GpuCapacityUnavailable("JOB_ALREADY_LEASED", "GPU job is owned by another worker")
        resource = await db.get(GpuResource, existing.resource_id)
        if resource is None:
            raise GpuCapacityUnavailable("RESOURCE_MISSING", "Leased GPU resource no longer exists")
        return LeaseGrant(
            existing.id, resource.id, resource.device_id, resource.node_name, existing.expires_at
        )
    try:
        await assert_gpu_quota(db, org_id, workload_type)
    except ComputeQuotaExceeded as exc:
        request.state = "blocked_quota"
        request.block_reason = exc.code
        _audit(db, request=request, event_type="denied", reason_code=exc.code)
        await db.flush()
        raise

    selected = await _ranked_request(db, node_name)
    if selected is None or selected.id != request.id:
        raise GpuCapacityUnavailable(
            "FAIR_SHARE_WAIT", "Another organization has the next fair-share turn"
        )

    stale_before = now - timedelta(seconds=compute_settings.gpu_resource_stale_seconds)
    resources = list(
        await db.scalars(
            select(GpuResource)
            .where(
                GpuResource.node_name == node_name,
                GpuResource.status == "online",
                GpuResource.last_seen_at >= stale_before,
                GpuResource.total_memory_mb >= requested_memory_mb,
            )
            .order_by(GpuResource.device_id)
            .with_for_update(skip_locked=True)
        )
    )
    active = list(
        await db.scalars(
            select(GpuLease).where(
                GpuLease.released_at.is_(None),
                GpuLease.resource_id.in_([item.id for item in resources]),
            )
        )
    )
    active_resources = {item.resource_id for item in active}
    free = [item for item in resources if item.id not in active_resources]
    if workload_type == "training":
        operational = sum(item.workload_type != "training" for item in active)
        training = sum(item.workload_type == "training" for item in active)
        if not training_capacity_available(
            online_resources=len(resources),
            active_operational=operational,
            active_training=training,
            reserve=compute_settings.min_inference_gpu_capacity,
        ):
            raise GpuCapacityUnavailable(
                "INFERENCE_CAPACITY_RESERVED", "GPU capacity is reserved for operational inference"
            )
    if not free:
        raise GpuCapacityUnavailable("NO_GPU_CAPACITY", "No compatible GPU is currently available")

    resource = free[0]
    expires = now + timedelta(seconds=compute_settings.gpu_lease_ttl_seconds)
    lease = GpuLease(
        request_id=request.id,
        resource_id=resource.id,
        job_id=job_id,
        org_id=org_id,
        workload_type=workload_type,
        priority=WORKLOAD_PRIORITIES[workload_type],
        lease_owner=lease_owner,
        acquired_at=now,
        heartbeat_at=now,
        expires_at=expires,
    )
    db.add(lease)
    await db.flush()
    request.state = "acquired"
    request.lease_id = lease.id
    _audit(db, request=request, lease=lease, event_type="acquired")
    gpu_lease_wait_seconds.labels(workload_type=workload_type).observe(
        max(0.0, (now - _as_utc(request.created_at)).total_seconds())
    )
    return LeaseGrant(lease.id, resource.id, resource.device_id, resource.node_name, expires)


async def renew_gpu_lease(db: AsyncSession, lease_id: str, lease_owner: str) -> datetime:
    now = datetime.now(UTC)
    expires = now + timedelta(seconds=compute_settings.gpu_lease_ttl_seconds)
    result = await db.execute(
        update(GpuLease)
        .where(
            GpuLease.id == lease_id,
            GpuLease.lease_owner == lease_owner,
            GpuLease.released_at.is_(None),
            GpuLease.expires_at > now,
        )
        .values(heartbeat_at=now, expires_at=expires)
    )
    if int(result.rowcount or 0) != 1:
        raise GpuCapacityUnavailable("LEASE_LOST", "GPU lease ownership was lost")
    await db.execute(
        update(GpuResource)
        .where(
            GpuResource.id
            == select(GpuLease.resource_id).where(GpuLease.id == lease_id).scalar_subquery()
        )
        .values(last_seen_at=now)
    )
    return expires


async def release_gpu_lease(
    db: AsyncSession, lease_id: str, lease_owner: str, *, reason: str = "completed"
) -> bool:
    lease = await db.scalar(select(GpuLease).where(GpuLease.id == lease_id).with_for_update())
    if lease is None or lease.released_at is not None:
        return False
    if lease.lease_owner != lease_owner:
        raise PermissionError("GPU lease is owned by another worker")
    await _close_lease(db, lease, now=datetime.now(UTC), reason=reason)
    return True
