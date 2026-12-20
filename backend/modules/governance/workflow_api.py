from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database.session import get_db
from backend.modules.governance.action_service import (
    action_to_out,
    get_action,
    list_actions,
    review_action,
)
from backend.modules.governance.domain_adapters import create_domain_recommendation
from backend.modules.governance.evaluation_api import router as evaluation_router
from backend.modules.governance.policy import Capability, require_capability
from backend.modules.governance.schemas import (
    ActionReviewIn,
    DomainRecommendationCreateIn,
    GovernedActionOut,
    ToolCallCreateIn,
    ToolCallOut,
    ToolExecutionIn,
    ToolResultIn,
)
from backend.modules.governance.tool_service import (
    create_tool_call,
    execute_tool_call,
    report_tool_result,
    tool_to_out,
)
from backend.modules.platform.identity.dependencies import (
    OrgUser,
    require_org_user,
    require_org_write,
)

router = APIRouter(prefix="/governance", tags=["governed-actions"])
router.include_router(evaluation_router, tags=["agent-evaluation"])


@router.post("/actions", response_model=GovernedActionOut, status_code=201)  # type: ignore[untyped-decorator]
async def register_domain_recommendation(
    body: DomainRecommendationCreateIn,
    org_user: OrgUser = Depends(require_org_write),
    db: AsyncSession = Depends(get_db),
) -> GovernedActionOut:
    row = await create_domain_recommendation(db, org_user=org_user, **body.model_dump())
    await db.commit()
    return await action_to_out(db, row)


@router.get("/actions", response_model=list[GovernedActionOut])  # type: ignore[untyped-decorator]
async def governed_action_queue(
    state: str | None = Query(default=None, max_length=24),
    domain: Literal["agriculture", "property_patrol", "warehouse", "agent"] | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    org_user: OrgUser = Depends(require_org_user),
    db: AsyncSession = Depends(get_db),
) -> list[GovernedActionOut]:
    rows = await list_actions(db, org_user=org_user, state=state, domain=domain, limit=limit)
    return [await action_to_out(db, row) for row in rows]


@router.get("/actions/{action_id}", response_model=GovernedActionOut)  # type: ignore[untyped-decorator]
async def governed_action_detail(
    action_id: str,
    org_user: OrgUser = Depends(require_org_user),
    db: AsyncSession = Depends(get_db),
) -> GovernedActionOut:
    return await action_to_out(
        db, await get_action(db, action_id=action_id, org_user=org_user)
    )


@router.post("/actions/{action_id}/review", response_model=GovernedActionOut)  # type: ignore[untyped-decorator]
async def governed_action_review(
    action_id: str,
    body: ActionReviewIn,
    org_user: OrgUser = Depends(require_capability(Capability.AGENT_TOOL_APPROVE)),
    db: AsyncSession = Depends(get_db),
) -> GovernedActionOut:
    row = await review_action(
        db, action_id=action_id, org_user=org_user, decision=body.decision,
        reason=body.reason, payload_checksum=body.payload_checksum,
    )
    await db.commit()
    return await action_to_out(db, row)


@router.post("/tool-calls", response_model=ToolCallOut, status_code=201)  # type: ignore[untyped-decorator]
async def request_tool_call(
    body: ToolCallCreateIn,
    org_user: OrgUser = Depends(require_org_user),
    db: AsyncSession = Depends(get_db),
) -> ToolCallOut:
    row = await create_tool_call(
        db, org_user=org_user, tool_name=body.tool_name, arguments=body.arguments,
        risk_level=body.risk_level, agent_run_id=body.agent_run_id,
    )
    await db.commit()
    return await tool_to_out(db, row)


@router.post("/tool-calls/{call_id}/execute", response_model=ToolCallOut)  # type: ignore[untyped-decorator]
async def execute_approved_tool_call(
    call_id: str,
    body: ToolExecutionIn,
    org_user: OrgUser = Depends(require_org_user),
    db: AsyncSession = Depends(get_db),
) -> ToolCallOut:
    row = await execute_tool_call(
        db, call_id=call_id, org_user=org_user, idempotency_key=body.idempotency_key
    )
    await db.commit()
    return await tool_to_out(db, row)


@router.post("/tool-calls/{call_id}/result", response_model=ToolCallOut)  # type: ignore[untyped-decorator]
async def complete_tool_call(
    call_id: str,
    body: ToolResultIn,
    org_user: OrgUser = Depends(require_capability(Capability.AGENT_TOOL_APPROVE)),
    db: AsyncSession = Depends(get_db),
) -> ToolCallOut:
    row = await report_tool_result(
        db, call_id=call_id, org_user=org_user, status=body.status,
        result=body.result, error=body.error,
    )
    await db.commit()
    return await tool_to_out(db, row)
