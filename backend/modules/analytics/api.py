from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.cache.redis import get_redis_client
from backend.core.config.runtime import settings
from backend.core.database.session import Session, get_db
from backend.modules.analytics.cache import get_cached_overview, set_cached_overview
from backend.modules.analytics.schemas import AnalyticsOverviewResponse
from backend.modules.analytics.service import build_analytics_overview
from backend.modules.flight.telemetry.repository import TelemetryRepository
from backend.modules.platform.identity.dependencies import OrgUser, require_org_user, require_user

router = APIRouter(prefix="/analytics", tags=["analytics"])
VALID_TELEMETRY_SUMMARY_RESOLUTIONS = {1, 10, 60}


@router.get("/overview", response_model=AnalyticsOverviewResponse)
async def overview(
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_user),
) -> dict[str, Any]:
    org_id = org_user.org_id
    redis = get_redis_client()
    cached = await get_cached_overview(redis, org_id)
    if cached is not None:
        return cached
    response = await build_analytics_overview(db, org_id)
    await set_cached_overview(
        redis, org_id, response, ttl=max(1, int(settings.analytics_cache_ttl_sec))
    )
    return response


@router.get("/flights/{flight_id}/telemetry/summary")
async def flight_telemetry_summary(
    flight_id: int,
    resolution: int = Query(10, description="Bucket size in seconds. One of 1, 10, or 60."),
    _user=Depends(require_user),
) -> dict[str, Any]:
    if resolution not in VALID_TELEMETRY_SUMMARY_RESOLUTIONS:
        raise HTTPException(
            status_code=422,
            detail=f"resolution must be one of {sorted(VALID_TELEMETRY_SUMMARY_RESOLUTIONS)}",
        )
    rows = await TelemetryRepository(Session).get_telemetry_summary(flight_id, resolution)
    return {
        "flight_id": flight_id,
        "resolution_s": resolution,
        "buckets": [
            {
                "ts": row.bucket_ts.isoformat(),
                "avg_alt": row.avg_alt,
                "min_alt": row.min_alt,
                "max_alt": row.max_alt,
                "avg_groundspeed": row.avg_groundspeed,
                "avg_battery_remaining": row.avg_battery_remaining,
                "min_battery_remaining": row.min_battery_remaining,
                "sample_count": row.sample_count,
            }
            for row in rows
        ],
    }
