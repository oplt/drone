"""Field-scoped geospatial-temporal crop intelligence."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database.session import get_db
from backend.modules.agriculture.fields.field_evolution_build import agriculture_field_evolution_service
from backend.modules.agriculture.fields.field_evolution_schemas import FieldEvolutionOut
from backend.modules.agriculture.routers import common as _common
from backend.modules.platform.identity.dependencies import OrgUser, require_org_user

router = APIRouter()


@router.get("/fields/{field_id}/evolution", response_model=FieldEvolutionOut)
async def get_field_evolution(
    field_id: int,
    min_quality_score: float = Query(0.6, ge=0, le=1),
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_user),
):
    await _common._owned_field(field_id, org_user, db)
    payload = await agriculture_field_evolution_service.for_field(
        db,
        field_id=field_id,
        user=org_user.user,
        min_quality_score=min_quality_score,
    )
    return FieldEvolutionOut.model_validate(payload)
