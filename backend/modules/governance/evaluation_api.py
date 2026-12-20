from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database.session import get_db
from backend.modules.governance.action_models import (
    AgentEvaluationDataset,
    AgentEvaluationItem,
)
from backend.modules.governance.evaluation_service import (
    add_item,
    create_dataset,
    dataset_payload,
    freeze_dataset,
    get_dataset,
    item_payload,
    review_item,
)
from backend.modules.governance.policy import Capability, require_capability
from backend.modules.governance.schemas import (
    EvaluationDatasetCreateIn,
    EvaluationItemCreateIn,
    EvaluationReviewIn,
)
from backend.modules.platform.identity.dependencies import OrgUser

router = APIRouter()


@router.post("/evaluation-datasets", status_code=201)  # type: ignore[untyped-decorator]
async def create_evaluation_dataset(
    body: EvaluationDatasetCreateIn,
    org_user: OrgUser = Depends(require_capability(Capability.AGENT_EVALUATE)),
    db: AsyncSession = Depends(get_db),
):
    row = await create_dataset(db, org_user=org_user, **body.model_dump())
    await db.commit()
    return await dataset_payload(db, row)


@router.get("/evaluation-datasets")  # type: ignore[untyped-decorator]
async def list_evaluation_datasets(
    org_user: OrgUser = Depends(require_capability(Capability.AGENT_EVALUATE)),
    db: AsyncSession = Depends(get_db),
):
    scope = (
        AgentEvaluationDataset.org_id == org_user.org_id
        if org_user.org_id is not None
        else AgentEvaluationDataset.owner_user_id == org_user.user.id
    )
    rows = list(
        (
            await db.scalars(
                select(AgentEvaluationDataset)
                .where(scope)
                .order_by(AgentEvaluationDataset.created_at.desc())
                .limit(100)
            )
        ).all()
    )
    return [await dataset_payload(db, row, include_items=False) for row in rows]


@router.get("/evaluation-datasets/{dataset_id}")  # type: ignore[untyped-decorator]
async def evaluation_dataset_detail(
    dataset_id: str,
    org_user: OrgUser = Depends(require_capability(Capability.AGENT_EVALUATE)),
    db: AsyncSession = Depends(get_db),
):
    return await dataset_payload(
        db, await get_dataset(db, dataset_id=dataset_id, org_user=org_user)
    )


@router.get("/evaluation-items")  # type: ignore[untyped-decorator]
async def evaluation_review_queue(
    review_status: Literal["pending", "reviewed"] = "pending",
    limit: int = Query(default=100, ge=1, le=500),
    org_user: OrgUser = Depends(require_capability(Capability.AGENT_EVALUATE)),
    db: AsyncSession = Depends(get_db),
):
    scope = (
        AgentEvaluationDataset.org_id == org_user.org_id
        if org_user.org_id is not None
        else AgentEvaluationDataset.owner_user_id == org_user.user.id
    )
    rows = list(
        (
            await db.scalars(
                select(AgentEvaluationItem)
                .join(AgentEvaluationDataset)
                .where(AgentEvaluationItem.review_status == review_status, scope)
                .order_by(AgentEvaluationItem.created_at.asc())
                .limit(limit)
            )
        ).all()
    )
    return [await item_payload(db, row) for row in rows]


@router.post("/evaluation-datasets/{dataset_id}/items", status_code=201)  # type: ignore[untyped-decorator]
async def add_evaluation_item(
    dataset_id: str,
    body: EvaluationItemCreateIn,
    org_user: OrgUser = Depends(require_capability(Capability.AGENT_EVALUATE)),
    db: AsyncSession = Depends(get_db),
):
    await add_item(db, dataset_id=dataset_id, org_user=org_user, **body.model_dump())
    await db.commit()
    dataset = await get_dataset(db, dataset_id=dataset_id, org_user=org_user)
    return await dataset_payload(db, dataset)


@router.post("/evaluation-items/{item_id}/review")  # type: ignore[untyped-decorator]
async def review_evaluation_item(
    item_id: str,
    body: EvaluationReviewIn,
    org_user: OrgUser = Depends(require_capability(Capability.AGENT_EVALUATE)),
    db: AsyncSession = Depends(get_db),
):
    item = await review_item(db, item_id=item_id, org_user=org_user, **body.model_dump())
    await db.commit()
    dataset = await get_dataset(db, dataset_id=item.dataset_id, org_user=org_user)
    return await dataset_payload(db, dataset)


@router.post("/evaluation-datasets/{dataset_id}/freeze")  # type: ignore[untyped-decorator]
async def freeze_evaluation_dataset(
    dataset_id: str,
    org_user: OrgUser = Depends(require_capability(Capability.AGENT_EVALUATE)),
    db: AsyncSession = Depends(get_db),
):
    dataset = await freeze_dataset(db, dataset_id=dataset_id, org_user=org_user)
    await db.commit()
    return await dataset_payload(db, dataset)
