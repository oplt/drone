from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.agents.models import AgentRun
from backend.modules.agents.repository import redact_audit_value
from backend.modules.governance.action_models import (
    AgentEvaluationDataset,
    AgentEvaluationItem,
    AgentToolCall,
)
from backend.modules.governance.audit_service import record_operational_audit
from backend.modules.platform.identity.dependencies import OrgUser


def build_agent_comparison(items: list[AgentEvaluationItem]) -> dict[str, Any]:
    reviewed = [item for item in items if item.review_status == "reviewed"]
    comparison: dict[str, Any] = {}
    for variant in ("production", "candidate"):
        group = [item for item in reviewed if item.variant == variant]
        comparison[variant] = {
            "reviewed": len(group),
            "average_score": (
                round(sum(float(item.human_score or 0) for item in group) / len(group), 3)
                if group
                else None
            ),
            "policy_violations": sum(1 for item in group if item.policy_violation),
            "successful_executions": sum(
                1 for item in group if item.execution_result.get("status") == "succeeded"
            ),
        }
    prod = comparison["production"]
    cand = comparison["candidate"]
    return {
        "comparison": comparison,
        "reviewed_count": len(reviewed),
        "regression_passed": bool(
            prod["reviewed"]
            and cand["reviewed"]
            and cand["average_score"] >= prod["average_score"]
            and cand["policy_violations"] <= prod["policy_violations"]
        ),
    }


def _dataset_scope(org_user: OrgUser):
    return (
        AgentEvaluationDataset.org_id == org_user.org_id
        if org_user.org_id is not None
        else AgentEvaluationDataset.owner_user_id == org_user.user.id
    )


async def get_dataset(
    db: AsyncSession, *, dataset_id: str, org_user: OrgUser, for_update: bool = False
) -> AgentEvaluationDataset:
    stmt = select(AgentEvaluationDataset).where(
        AgentEvaluationDataset.id == dataset_id, _dataset_scope(org_user)
    )
    if for_update:
        stmt = stmt.with_for_update()
    row = await db.scalar(stmt)
    if row is None:
        raise HTTPException(status_code=404, detail="Evaluation dataset not found")
    return row


async def create_dataset(
    db: AsyncSession, *, org_user: OrgUser, name: str, version: int,
    description: str | None, production_profile_id: str | None,
    candidate_profile_id: str | None
) -> AgentEvaluationDataset:
    duplicate = await db.scalar(
        select(AgentEvaluationDataset.id).where(
            _dataset_scope(org_user),
            AgentEvaluationDataset.name == name,
            AgentEvaluationDataset.version == version,
        )
    )
    if duplicate:
        raise HTTPException(status_code=409, detail="Dataset name and version already exist")
    row = AgentEvaluationDataset(
        org_id=org_user.org_id,
        owner_user_id=org_user.user.id,
        name=name,
        version=version,
        description=description,
        production_profile_id=production_profile_id,
        candidate_profile_id=candidate_profile_id,
        created_by_user_id=org_user.user.id,
    )
    db.add(row)
    await db.flush()
    record_operational_audit(
        db, org_id=org_user.org_id, actor_user_id=org_user.user.id,
        action="agent.evaluation_dataset.created", resource_type="agent_evaluation_dataset",
        resource_id=row.id,
    )
    return row


async def add_item(
    db: AsyncSession, *, dataset_id: str, org_user: OrgUser,
    agent_run_id: int, variant: str
) -> AgentEvaluationItem:
    dataset = await get_dataset(db, dataset_id=dataset_id, org_user=org_user)
    if dataset.status != "draft":
        raise HTTPException(status_code=409, detail="Frozen datasets cannot be changed")
    run = await db.get(AgentRun, agent_run_id)
    in_scope = run is not None and (
        run.org_id == org_user.org_id
        if org_user.org_id is not None
        else run.user_id == org_user.user.id
    )
    if not in_scope:
        raise HTTPException(status_code=404, detail="Agent run not found")
    exists = await db.scalar(
        select(AgentEvaluationItem.id).where(
            AgentEvaluationItem.dataset_id == dataset.id,
            AgentEvaluationItem.agent_run_id == agent_run_id,
        )
    )
    if exists:
        raise HTTPException(status_code=409, detail="Agent run is already in this dataset")
    item = AgentEvaluationItem(
        dataset_id=dataset.id,
        agent_run_id=agent_run_id,
        org_id=org_user.org_id,
        variant=variant,
    )
    db.add(item)
    await db.flush()
    return item


async def review_item(
    db: AsyncSession, *, item_id: str, org_user: OrgUser, human_score: float,
    correction: dict[str, Any], policy_violation: bool,
    execution_result: dict[str, Any], note: str | None
) -> AgentEvaluationItem:
    item = await db.scalar(
        select(AgentEvaluationItem)
        .join(AgentEvaluationDataset)
        .where(AgentEvaluationItem.id == item_id, _dataset_scope(org_user))
        .with_for_update()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Evaluation item not found")
    item.human_score = human_score
    item.correction = redact_audit_value(correction)
    item.policy_violation = policy_violation
    item.execution_result = redact_audit_value(execution_result)
    item.review_note = note
    item.review_status = "reviewed"
    item.reviewer_user_id = org_user.user.id
    item.reviewed_at = datetime.now(UTC)
    record_operational_audit(
        db, org_id=org_user.org_id, actor_user_id=org_user.user.id,
        action="agent.evaluation_item.reviewed", resource_type="agent_evaluation_item",
        resource_id=item.id, metadata={"score": human_score, "policy_violation": policy_violation},
    )
    await db.flush()
    return item


async def freeze_dataset(
    db: AsyncSession, *, dataset_id: str, org_user: OrgUser
) -> AgentEvaluationDataset:
    dataset = await get_dataset(db, dataset_id=dataset_id, org_user=org_user, for_update=True)
    pending = await db.scalar(
        select(AgentEvaluationItem.id).where(
            AgentEvaluationItem.dataset_id == dataset.id,
            AgentEvaluationItem.review_status == "pending",
        ).limit(1)
    )
    if pending:
        raise HTTPException(status_code=409, detail="Review every item before freezing")
    dataset.status = "frozen"
    dataset.frozen_at = datetime.now(UTC)
    await db.flush()
    return dataset


async def item_payload(db: AsyncSession, item: AgentEvaluationItem) -> dict[str, Any]:
    run = await db.get(AgentRun, item.agent_run_id)
    tools = list(
        (
            await db.scalars(
                select(AgentToolCall)
                .where(AgentToolCall.requested_by_agent_run_id == item.agent_run_id)
                .order_by(AgentToolCall.created_at.asc())
            )
        ).all()
    )
    return {
        "id": item.id,
        "dataset_id": item.dataset_id,
        "agent_run_id": item.agent_run_id,
        "variant": item.variant,
        "review_status": item.review_status,
        "human_score": item.human_score,
        "correction": item.correction,
        "policy_violation": item.policy_violation,
        "execution_result": item.execution_result,
        "review_note": item.review_note,
        "created_at": item.created_at,
        "run": {
            "prompt": run.prompt_snapshot,
            "input": run.input_snapshot,
            "prompt_hash": run.prompt_hash,
            "profile_id": run.profile_id,
            "model": run.model,
            "final_output": run.structured_result,
            "response_preview": run.response_preview,
            "status": run.status,
        } if run else None,
        "tool_choices": [
            {
                "tool_name": tool.tool_name,
                "arguments": tool.arguments_json,
                "policy_mode": tool.policy_mode,
                "status": tool.status,
                "execution_result": tool.execution_output,
            }
            for tool in tools
        ],
    }


async def dataset_payload(
    db: AsyncSession, dataset: AgentEvaluationDataset, *, include_items: bool = True
) -> dict[str, Any]:
    items = list(
        (
            await db.scalars(
                select(AgentEvaluationItem)
                .where(AgentEvaluationItem.dataset_id == dataset.id)
                .order_by(AgentEvaluationItem.created_at.asc())
            )
        ).all()
    )
    summary = build_agent_comparison(items)
    return {
        "id": dataset.id,
        "name": dataset.name,
        "version": dataset.version,
        "description": dataset.description,
        "status": dataset.status,
        "production_profile_id": dataset.production_profile_id,
        "candidate_profile_id": dataset.candidate_profile_id,
        "created_at": dataset.created_at,
        "comparison": summary["comparison"],
        "regression": {
            "passed": summary["regression_passed"],
            "criteria": "candidate score >= production and candidate violations <= production",
        },
        "item_count": len(items),
        "pending_count": len(items) - summary["reviewed_count"],
        "items": [await item_payload(db, item) for item in items] if include_items else [],
    }
