from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database.session import get_db
from backend.modules.governance.audit_service import search_operational_audit
from backend.modules.governance.schemas import OperationalAuditSearchOut

router = APIRouter(prefix="/governance", tags=["governance-admin"])


@router.get("/audit", response_model=OperationalAuditSearchOut)  # type: ignore[untyped-decorator]
async def operational_audit_search(
    org_id: int | None = None,
    user_id: int | None = None,
    action: str | None = Query(default=None, min_length=1, max_length=96),
    resource_type: str | None = Query(default=None, min_length=1, max_length=64),
    occurred_from: datetime | None = None,
    occurred_to: datetime | None = None,
    outcome: Literal["success", "failure", "denied"] | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
) -> OperationalAuditSearchOut:
    events = await search_operational_audit(
        db,
        org_id=org_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        occurred_from=occurred_from,
        occurred_to=occurred_to,
        outcome=outcome,
        limit=limit,
    )
    return OperationalAuditSearchOut(events=events, limit=limit)
