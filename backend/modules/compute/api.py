from __future__ import annotations

from typing import cast

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database.session import get_db
from backend.modules.compute.inventory_service import register_gpu_resource
from backend.modules.compute.models import (
    GpuLease,
    GpuLeaseAudit,
    GpuLeaseRequest,
    GpuResource,
    OrganizationComputeQuota,
)
from backend.modules.compute.quota_service import get_quota, usage_snapshot
from backend.modules.compute.schemas import (
    ComputeOverviewOut,
    ComputeQuotaIn,
    ComputeQuotaOut,
    ComputeUsageOut,
    GpuHeartbeatIn,
    GpuResourceOut,
    GpuStatusIn,
)
from backend.modules.compute.usage_read_service import usage_snapshots
from backend.modules.platform.identity.dependencies import require_admin, require_user
from backend.modules.platform.identity.models import User
from backend.modules.platform.organizations.models import Organization

tenant_router = APIRouter(prefix="/compute", tags=["compute"])
admin_router = APIRouter(
    prefix="/compute", tags=["compute-admin"], dependencies=[Depends(require_admin)]
)


async def _resource_outputs(db: AsyncSession) -> list[GpuResourceOut]:
    resources = list(
        await db.scalars(select(GpuResource).order_by(GpuResource.node_name, GpuResource.device_id))
    )
    active = list(await db.scalars(select(GpuLease).where(GpuLease.released_at.is_(None))))
    by_resource = {lease.resource_id: lease for lease in active}
    return [
        GpuResourceOut(
            id=item.id,
            device_id=item.device_id,
            node_name=item.node_name,
            worker_name=item.worker_name,
            total_memory_mb=item.total_memory_mb,
            capabilities=item.capabilities,
            status=item.status,
            last_seen_at=item.last_seen_at,
            active_job_id=by_resource[item.id].job_id if item.id in by_resource else None,
            active_org_id=by_resource[item.id].org_id if item.id in by_resource else None,
            active_workload_type=(
                by_resource[item.id].workload_type if item.id in by_resource else None
            ),
            lease_expires_at=(by_resource[item.id].expires_at if item.id in by_resource else None),
        )
        for item in resources
    ]


@tenant_router.get("/quota", response_model=ComputeQuotaOut)  # type: ignore[untyped-decorator]
async def read_org_compute_quota(
    db: AsyncSession = Depends(get_db), user: User = Depends(require_user)
) -> ComputeQuotaOut:
    if user.org_id is None:
        raise HTTPException(status_code=409, detail="User has no organization scope")
    return (await get_quota(db, user.org_id)).output(user.org_id)


@tenant_router.get("/usage", response_model=ComputeUsageOut)  # type: ignore[untyped-decorator]
async def read_org_compute_usage(
    db: AsyncSession = Depends(get_db), user: User = Depends(require_user)
) -> ComputeUsageOut:
    if user.org_id is None:
        raise HTTPException(status_code=409, detail="User has no organization scope")
    return await usage_snapshot(db, user.org_id)


@admin_router.get("/resources", response_model=list[GpuResourceOut])  # type: ignore[untyped-decorator]
async def list_gpu_resources(db: AsyncSession = Depends(get_db)) -> list[GpuResourceOut]:
    return await _resource_outputs(db)


@admin_router.post("/resources/heartbeat", response_model=GpuResourceOut)  # type: ignore[untyped-decorator]
async def heartbeat_gpu_resource(
    payload: GpuHeartbeatIn, db: AsyncSession = Depends(get_db)
) -> GpuResourceOut:
    resource = await register_gpu_resource(db, **payload.model_dump())
    await db.commit()
    return cast(GpuResourceOut, GpuResourceOut.model_validate(resource))


@admin_router.put("/resources/{resource_id}/status", response_model=GpuResourceOut)  # type: ignore[untyped-decorator]
async def set_gpu_resource_status(
    resource_id: str, payload: GpuStatusIn, db: AsyncSession = Depends(get_db)
) -> GpuResourceOut:
    resource = await db.get(GpuResource, resource_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="GPU resource not found")
    resource.status = payload.status
    await db.commit()
    return cast(GpuResourceOut, GpuResourceOut.model_validate(resource))


@admin_router.put("/organizations/{org_id}/quota", response_model=ComputeQuotaOut)  # type: ignore[untyped-decorator]
async def set_org_compute_quota(
    org_id: int,
    payload: ComputeQuotaIn,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> ComputeQuotaOut:
    if await db.get(Organization, org_id) is None:
        raise HTTPException(status_code=404, detail="Organization not found")
    quota = await db.get(OrganizationComputeQuota, org_id)
    if quota is None:
        quota = OrganizationComputeQuota(org_id=org_id, **payload.model_dump())
        db.add(quota)
    else:
        for key, value in payload.model_dump().items():
            setattr(quota, key, value)
    quota.updated_by_user_id = admin.id
    await db.commit()
    await db.refresh(quota)
    return (await get_quota(db, org_id)).output(org_id)


@admin_router.get("/overview", response_model=ComputeOverviewOut)  # type: ignore[untyped-decorator]
async def compute_overview(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> ComputeOverviewOut:
    total_organizations = int(await db.scalar(select(func.count()).select_from(Organization)) or 0)
    org_ids = list(
        await db.scalars(
            select(Organization.id)
            .order_by(Organization.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    usage = await usage_snapshots(db, org_ids)
    queue_rows = (
        await db.execute(
            select(GpuLeaseRequest.workload_type, func.count())
            .where(GpuLeaseRequest.state.in_(("queued", "blocked_quota")))
            .group_by(GpuLeaseRequest.workload_type)
        )
    ).all()
    active = int(
        await db.scalar(
            select(func.count()).select_from(GpuLease).where(GpuLease.released_at.is_(None))
        )
        or 0
    )
    return ComputeOverviewOut(
        resources=await _resource_outputs(db),
        usage=usage,
        queue_by_workload={str(name): int(count) for name, count in queue_rows},
        active_leases=active,
        page=page,
        page_size=page_size,
        total_organizations=total_organizations,
    )


@admin_router.get("/audit")  # type: ignore[untyped-decorator]
async def compute_lease_audit(
    org_id: int | None = None,
    job_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(GpuLeaseAudit).order_by(GpuLeaseAudit.created_at.desc()).limit(limit)
    if org_id is not None:
        stmt = stmt.where(GpuLeaseAudit.org_id == org_id)
    if job_id:
        stmt = stmt.where(GpuLeaseAudit.job_id == job_id)
    rows = list(await db.scalars(stmt))
    return {
        "events": [
            {
                "id": item.id,
                "lease_id": item.lease_id,
                "request_id": item.request_id,
                "resource_id": item.resource_id,
                "job_id": item.job_id,
                "org_id": item.org_id,
                "event_type": item.event_type,
                "reason_code": item.reason_code,
                "details": item.details,
                "created_at": item.created_at,
            }
            for item in rows
        ]
    }
