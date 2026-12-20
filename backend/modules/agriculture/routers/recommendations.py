from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database.session import get_db
from backend.modules.agriculture.recommendation_service import (
    verified_agriculture_recommendations,
)
from backend.modules.governance.action_service import action_to_out
from backend.modules.governance.schemas import GovernedActionOut
from backend.modules.platform.identity.dependencies import OrgUser, require_org_write

router = APIRouter()


class AgricultureRecommendationIn(BaseModel):
    finding_ids: list[str] = Field(min_length=1, max_length=64)
    recommendation_kind: Literal[
        "inspection_proposal", "intervention_proposal", "export_proposal"
    ] = "inspection_proposal"
    rationale: str | None = Field(default=None, max_length=2000)


@router.post("/recommendations", response_model=GovernedActionOut, status_code=201)  # type: ignore[untyped-decorator]
async def create_verified_recommendation(
    body: AgricultureRecommendationIn,
    org_user: OrgUser = Depends(require_org_write),
    db: AsyncSession = Depends(get_db),
) -> GovernedActionOut:
    action = await verified_agriculture_recommendations.create(
        db,
        org_user=org_user,
        finding_ids=body.finding_ids,
        recommendation_kind=body.recommendation_kind,
        rationale=body.rationale,
    )
    await db.commit()
    return await action_to_out(db, action)
