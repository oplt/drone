"""Phase 11 agriculture routes: packs, learning, sync, closed-loop."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database.session import get_db
from backend.modules.agriculture.closed_loop import (
    collect_closed_loop,
    execute_closed_loop_action,
)
from backend.modules.agriculture.fields.field_sync import apply_sync_ops
from backend.modules.agriculture.outcome_learning import (
    collect_field_learning_inputs,
    refresh_learning_feedback,
)
from backend.modules.agriculture.phase11_schemas import (
    ClosedLoopExecuteOut,
    SolutionPackAssignIn,
    SyncIn,
    SyncOut,
)
from backend.modules.agriculture.routers import common as _common
from backend.modules.agriculture.service import agriculture_service
from backend.modules.agriculture.solution_packs import (
    catalog_out,
    get_pack,
    merge_pack_metadata,
    pack_to_out,
)
from backend.modules.platform.identity.dependencies import (
    OrgUser,
    require_org_user,
    require_org_write,
)

router = APIRouter()


@router.get("/solution-packs")
async def list_solution_packs(
    org_user: OrgUser = Depends(require_org_user),
) -> list[dict[str, Any]]:
    del org_user
    return catalog_out()


@router.put("/fields/{field_id}/solution-pack")
async def assign_solution_pack(
    field_id: int,
    body: SolutionPackAssignIn,
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_write),
) -> dict[str, Any]:
    await _common._owned_field(field_id, org_user, db)
    if body.pack_id and get_pack(body.pack_id) is None:
        raise HTTPException(status_code=422, detail="unknown_solution_pack")
    profile = await agriculture_service.get_or_create_profile(
        db, field_id=field_id, user=org_user.user
    )
    profile.metadata_json = merge_pack_metadata(profile.metadata_json, body.pack_id)
    await db.commit()
    await db.refresh(profile)
    pack = get_pack(body.pack_id)
    return {
        "field_id": field_id,
        "pack_id": body.pack_id,
        "pack": pack_to_out(pack) if pack is not None else None,
        "metadata": dict(profile.metadata_json or {}),
    }


@router.get("/fields/{field_id}/outcome-learning")
async def get_outcome_learning(
    field_id: int,
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_user),
) -> dict[str, Any]:
    await _common._owned_field(field_id, org_user, db)
    return await collect_field_learning_inputs(
        db, field_id=field_id, org_user=org_user
    )


@router.post("/fields/{field_id}/outcome-learning/refresh")
async def refresh_outcome_learning(
    field_id: int,
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_write),
) -> dict[str, Any]:
    await _common._owned_field(field_id, org_user, db)
    payload = await refresh_learning_feedback(
        db, field_id=field_id, org_user=org_user
    )
    await db.commit()
    return payload


@router.post("/sync", response_model=SyncOut)
async def sync_field_ops(
    body: SyncIn,
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_user),
) -> SyncOut:
    result = await apply_sync_ops(
        db,
        user=org_user.user,
        ops=[item.model_dump() for item in body.ops],
    )
    await db.commit()
    return SyncOut.model_validate(result)


@router.get("/fields/{field_id}/closed-loop")
async def get_closed_loop(
    field_id: int,
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_user),
) -> dict[str, Any]:
    await _common._owned_field(field_id, org_user, db)
    return await collect_closed_loop(db, field_id=field_id, org_user=org_user)


@router.post(
    "/closed-loop/actions/{action_id}/execute",
    response_model=ClosedLoopExecuteOut,
)
async def execute_closed_loop(
    action_id: str,
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_write),
) -> ClosedLoopExecuteOut:
    result = await execute_closed_loop_action(
        db, action_id=action_id, org_user=org_user
    )
    await db.commit()
    return ClosedLoopExecuteOut.model_validate(result)
