from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.agents.repository import redact_audit_value
from backend.modules.governance.action_models import (
    AgentToolCall,
    GovernedAction,
    GovernedActionEvent,
)
from backend.modules.governance.audit_service import record_operational_audit
from backend.modules.governance.schemas import GovernedActionOut
from backend.modules.platform.identity.dependencies import OrgUser


def canonical_checksum(value: object) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def protected_action_payload(action: GovernedAction) -> dict[str, Any]:
    return {
        "domain": action.domain,
        "subject_type": action.subject_type,
        "subject_id": action.subject_id,
        "action_kind": action.action_kind,
        "recommendation": action.recommendation,
        "observation_refs": action.observation_refs,
        "evidence_refs": action.evidence_refs,
        "model_version": action.model_version,
        "uncertainty": action.uncertainty,
        "operational_rule": action.operational_rule,
        "risk_level": action.risk_level,
    }


def scope_clause(model: type[GovernedAction] | type[AgentToolCall], org_user: OrgUser):
    return (
        model.org_id == org_user.org_id
        if org_user.org_id is not None
        else model.owner_user_id == org_user.user.id
    )


def transition_action(
    db: AsyncSession,
    action: GovernedAction,
    *,
    event_type: str,
    to_state: str,
    actor_user_id: int | None,
    reason: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    previous = action.state
    action.state = to_state
    db.add(
        GovernedActionEvent(
            action_id=action.id,
            org_id=action.org_id,
            actor_user_id=actor_user_id,
            event_type=event_type,
            from_state=previous,
            to_state=to_state,
            reason=reason,
            details=details or {},
        )
    )


async def create_action(
    db: AsyncSession,
    *,
    org_id: int | None,
    owner_user_id: int | None,
    domain: str,
    subject_type: str,
    subject_id: str,
    action_kind: str,
    recommendation: dict[str, Any],
    observation_refs: list[Any],
    evidence_refs: list[Any],
    model_version: str | None,
    uncertainty: dict[str, Any],
    operational_rule: dict[str, Any],
    risk_level: str,
    requires_approval: bool,
    created_by_user_id: int | None,
    created_by_agent_run_id: int | None = None,
) -> GovernedAction:
    sanitized_recommendation = redact_audit_value(recommendation)
    protected = {
        "domain": domain,
        "subject_type": subject_type,
        "subject_id": subject_id,
        "action_kind": action_kind,
        "recommendation": sanitized_recommendation,
        "observation_refs": observation_refs,
        "evidence_refs": evidence_refs,
        "model_version": model_version,
        "uncertainty": uncertainty,
        "operational_rule": operational_rule,
        "risk_level": risk_level,
    }
    initial_state = "pending_approval" if requires_approval else "approved"
    action = GovernedAction(
        org_id=org_id,
        owner_user_id=owner_user_id,
        domain=domain,
        subject_type=subject_type,
        subject_id=subject_id,
        action_kind=action_kind,
        state=initial_state,
        recommendation=sanitized_recommendation,
        observation_refs=observation_refs,
        evidence_refs=evidence_refs,
        model_version=model_version,
        uncertainty=uncertainty,
        operational_rule=operational_rule,
        risk_level=risk_level,
        requires_approval=requires_approval,
        payload_checksum=canonical_checksum(protected),
        created_by_agent_run_id=created_by_agent_run_id,
        created_by_user_id=created_by_user_id,
    )
    if not requires_approval:
        action.approved_checksum = action.payload_checksum
        action.reviewed_at = datetime.now(UTC)
    db.add(action)
    await db.flush()
    db.add(
        GovernedActionEvent(
            action_id=action.id,
            org_id=org_id,
            actor_user_id=created_by_user_id,
            event_type="recommendation.created",
            from_state=None,
            to_state=initial_state,
            details={"requires_approval": requires_approval},
        )
    )
    record_operational_audit(
        db,
        org_id=org_id,
        actor_user_id=created_by_user_id,
        action="governed_action.created",
        resource_type=domain,
        resource_id=action.id,
        metadata={"action_kind": action_kind, "risk_level": risk_level},
    )
    return action


async def get_action(
    db: AsyncSession, *, action_id: str, org_user: OrgUser, for_update: bool = False
) -> GovernedAction:
    stmt = select(GovernedAction).where(
        GovernedAction.id == action_id, scope_clause(GovernedAction, org_user)
    )
    if for_update:
        stmt = stmt.with_for_update()
    action = await db.scalar(stmt)
    if action is None:
        raise HTTPException(status_code=404, detail="Governed action not found")
    return action


async def list_actions(
    db: AsyncSession,
    *,
    org_user: OrgUser,
    state: str | None,
    domain: str | None,
    limit: int,
) -> list[GovernedAction]:
    stmt = select(GovernedAction).where(scope_clause(GovernedAction, org_user))
    if state:
        stmt = stmt.where(GovernedAction.state == state)
    if domain:
        stmt = stmt.where(GovernedAction.domain == domain)
    rows = await db.scalars(stmt.order_by(GovernedAction.created_at.desc()).limit(limit))
    return list(rows.all())


async def review_action(
    db: AsyncSession,
    *,
    action_id: str,
    org_user: OrgUser,
    decision: str,
    reason: str,
    payload_checksum: str,
) -> GovernedAction:
    action = await get_action(db, action_id=action_id, org_user=org_user, for_update=True)
    if action.state != "pending_approval":
        raise HTTPException(status_code=409, detail="Action is not awaiting approval")
    if canonical_checksum(protected_action_payload(action)) != action.payload_checksum:
        raise HTTPException(status_code=409, detail="Recommendation payload integrity failed")
    if payload_checksum != action.payload_checksum:
        raise HTTPException(status_code=409, detail="Recommendation changed; refresh before review")
    now = datetime.now(UTC)
    action.reviewed_by_user_id = org_user.user.id
    action.review_reason = reason
    action.reviewed_at = now
    target = "approved" if decision == "approve" else "rejected"
    if decision == "approve":
        action.approved_checksum = action.payload_checksum
    transition_action(
        db,
        action,
        event_type=f"recommendation.{target}",
        to_state=target,
        actor_user_id=org_user.user.id,
        reason=reason,
    )
    tool = await db.scalar(select(AgentToolCall).where(AgentToolCall.action_id == action.id))
    if tool is not None:
        tool.status = "approved" if decision == "approve" else "denied"
        tool.approved_by_user_id = org_user.user.id if decision == "approve" else None
        tool.approved_at = now if decision == "approve" else None
    record_operational_audit(
        db,
        org_id=action.org_id,
        actor_user_id=org_user.user.id,
        action=f"governed_action.{target}",
        resource_type=action.domain,
        resource_id=action.id,
        outcome="success" if decision == "approve" else "denied",
        metadata={"reason": reason, "payload_checksum": payload_checksum},
    )
    await db.flush()
    return action


async def action_to_out(db: AsyncSession, action: GovernedAction) -> GovernedActionOut:
    events = list(
        (
            await db.scalars(
                select(GovernedActionEvent)
                .where(GovernedActionEvent.action_id == action.id)
                .order_by(GovernedActionEvent.created_at.asc())
            )
        ).all()
    )
    payload = GovernedActionOut.model_validate(action).model_dump()
    payload["events"] = [
        {
            "id": row.id,
            "event_type": row.event_type,
            "from_state": row.from_state,
            "to_state": row.to_state,
            "reason": row.reason,
            "details": row.details,
            "actor_user_id": row.actor_user_id,
            "created_at": row.created_at,
        }
        for row in events
    ]
    return GovernedActionOut.model_validate(payload)
