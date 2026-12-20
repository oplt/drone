from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.agents.models import AgentRun
from backend.modules.agents.repository import redact_audit_value
from backend.modules.governance.action_models import AgentToolCall, GovernedAction
from backend.modules.governance.action_service import (
    action_to_out,
    canonical_checksum,
    create_action,
    get_action,
    protected_action_payload,
    transition_action,
)
from backend.modules.governance.audit_service import record_operational_audit
from backend.modules.governance.schemas import ToolCallOut
from backend.modules.governance.tool_policy import decide_tool_policy
from backend.modules.platform.identity.dependencies import OrgUser
from backend.modules.platform.integrations.webhooks.service import webhook_dispatch_service

_MAX_ARGUMENT_BYTES = 32_000


def _tool_scope(org_user: OrgUser):
    return (
        AgentToolCall.org_id == org_user.org_id
        if org_user.org_id is not None
        else AgentToolCall.owner_user_id == org_user.user.id
    )


async def create_tool_call(
    db: AsyncSession,
    *,
    org_user: OrgUser,
    tool_name: str,
    arguments: dict[str, Any],
    risk_level: str | None,
    agent_run_id: int | None,
) -> AgentToolCall:
    sanitized = redact_audit_value(arguments)
    encoded = json.dumps(sanitized, default=str).encode("utf-8")
    if len(encoded) > _MAX_ARGUMENT_BYTES:
        raise HTTPException(status_code=413, detail="Tool arguments exceed 32 KiB")
    run = None
    if agent_run_id is not None:
        run = await db.get(AgentRun, agent_run_id)
        in_scope = run is not None and (
            run.org_id == org_user.org_id
            if org_user.org_id is not None
            else run.user_id == org_user.user.id
        )
        if not in_scope:
            raise HTTPException(status_code=404, detail="Agent run not found")
    decision = decide_tool_policy(tool_name, requested_risk=risk_level)
    allowed = decision.allowed and (
        org_user.org_id is not None or decision.policy.read_only
    )
    policy_reason = (
        decision.policy.reason
        if allowed or not decision.allowed
        else "External tool calls require an organization-scoped integration"
    )
    requires_approval = decision.requires_approval
    action = await create_action(
        db,
        org_id=org_user.org_id,
        owner_user_id=org_user.user.id,
        domain="agent",
        subject_type="agent_run" if agent_run_id else "agent_request",
        subject_id=str(agent_run_id or org_user.user.id),
        action_kind=f"agent.tool.{tool_name}",
        recommendation={"tool_name": tool_name, "arguments": sanitized},
        observation_refs=[{"agent_run_id": agent_run_id}] if agent_run_id else [],
        evidence_refs=[],
        model_version=run.model if run is not None else None,
        uncertainty={},
        operational_rule={"mode": decision.policy.mode.value, "reason": policy_reason},
        risk_level=decision.policy.risk_level,
        requires_approval=requires_approval,
        created_by_user_id=org_user.user.id,
        created_by_agent_run_id=agent_run_id,
    )
    status = "pending_approval" if requires_approval else "approved"
    if not allowed:
        action.approved_checksum = None
        status = "denied"
        transition_action(
            db,
            action,
            event_type="tool.denied",
            to_state="denied",
            actor_user_id=org_user.user.id,
            reason=policy_reason,
        )
    tool = AgentToolCall(
        action_id=action.id,
        org_id=org_user.org_id,
        owner_user_id=org_user.user.id,
        requested_by_agent_run_id=agent_run_id,
        tool_name=tool_name,
        arguments_json=sanitized,
        arguments_checksum=canonical_checksum(sanitized),
        policy_mode=decision.policy.mode.value,
        policy_reason=policy_reason,
        risk_level=decision.policy.risk_level,
        status=status,
    )
    db.add(tool)
    await db.flush()
    record_operational_audit(
        db,
        org_id=org_user.org_id,
        actor_user_id=org_user.user.id,
        action="agent.tool.requested",
        resource_type="agent_tool_call",
        resource_id=tool.id,
        outcome="denied" if status == "denied" else "success",
        metadata={"tool_name": tool_name, "policy_mode": decision.policy.mode.value},
    )
    return tool


async def get_tool_call(
    db: AsyncSession, *, call_id: str, org_user: OrgUser
) -> AgentToolCall:
    call = await db.scalar(
        select(AgentToolCall).where(AgentToolCall.id == call_id, _tool_scope(org_user))
    )
    if call is None:
        raise HTTPException(status_code=404, detail="Tool call not found")
    return call


async def execute_tool_call(
    db: AsyncSession, *, call_id: str, org_user: OrgUser, idempotency_key: str
) -> AgentToolCall:
    call = await get_tool_call(db, call_id=call_id, org_user=org_user)
    action = await get_action(
        db, action_id=call.action_id, org_user=org_user, for_update=True
    )
    if action.execution_idempotency_key:
        if action.execution_idempotency_key != idempotency_key:
            raise HTTPException(status_code=409, detail="Execution already used another key")
        return call
    if call.status != "approved" or action.state != "approved":
        raise HTTPException(status_code=409, detail="Tool call has not received required approval")
    if action.approved_checksum != action.payload_checksum:
        raise HTTPException(status_code=409, detail="Approved payload checksum is stale")
    if canonical_checksum(protected_action_payload(action)) != action.payload_checksum:
        raise HTTPException(status_code=409, detail="Approved payload integrity failed")
    if call.arguments_checksum != canonical_checksum(call.arguments_json):
        raise HTTPException(status_code=409, detail="Tool arguments changed after policy review")
    action.execution_idempotency_key = idempotency_key
    action.executed_at = datetime.now(UTC)
    if call.tool_name == "evidence.read":
        result = {"evidence": action.evidence_refs, "observations": action.observation_refs}
        call.execution_output = result
        call.status = "succeeded"
        action.execution_result = result
        transition_action(
            db,
            action,
            event_type="execution.succeeded",
            to_state="succeeded",
            actor_user_id=org_user.user.id,
        )
    else:
        await _dispatch_external_tool(
            db, action=action, call=call, org_user=org_user,
            idempotency_key=idempotency_key,
        )
    record_operational_audit(
        db,
        org_id=action.org_id,
        actor_user_id=org_user.user.id,
        action="agent.tool.executed",
        resource_type="agent_tool_call",
        resource_id=call.id,
        metadata={"tool_name": call.tool_name, "idempotency_key": idempotency_key},
    )
    await db.flush()
    return call


async def _dispatch_external_tool(
    db: AsyncSession,
    *,
    action: GovernedAction,
    call: AgentToolCall,
    org_user: OrgUser,
    idempotency_key: str,
) -> None:
    outbox = await webhook_dispatch_service.enqueue(
        db,
        org_id=action.org_id,
        event_type="agent.tool.execution_requested",
        idempotency_key=f"agent-tool:{call.id}:{idempotency_key}",
        payload={
            "tool_call_id": call.id,
            "action_id": action.id,
            "tool_name": call.tool_name,
            "arguments": call.arguments_json,
            "approved_by_user_id": call.approved_by_user_id,
            "approved_checksum": action.approved_checksum,
        },
    )
    call.outbox_event_id = outbox.id if outbox is not None else None
    call.execution_output = {
        "dispatch": "accepted",
        "outbox_event_id": call.outbox_event_id,
    }
    call.status = "executing"
    action.execution_result = call.execution_output
    transition_action(
        db,
        action,
        event_type="execution.dispatched",
        to_state="executing",
        actor_user_id=org_user.user.id,
    )


async def report_tool_result(
    db: AsyncSession,
    *,
    call_id: str,
    org_user: OrgUser,
    status: str,
    result: dict[str, Any],
    error: str | None,
) -> AgentToolCall:
    call = await get_tool_call(db, call_id=call_id, org_user=org_user)
    action = await get_action(
        db, action_id=call.action_id, org_user=org_user, for_update=True
    )
    if call.status != "executing":
        raise HTTPException(status_code=409, detail="Tool call is not executing")
    call.status = status
    call.execution_output = redact_audit_value(result)
    call.execution_error = error
    action.execution_result = {"result": call.execution_output, "error": error}
    transition_action(
        db,
        action,
        event_type=f"execution.{status}",
        to_state=status,
        actor_user_id=org_user.user.id,
        reason=error,
    )
    record_operational_audit(
        db,
        org_id=action.org_id,
        actor_user_id=org_user.user.id,
        action=f"agent.tool.{status}",
        resource_type="agent_tool_call",
        resource_id=call.id,
        outcome="success" if status == "succeeded" else "failure",
    )
    await db.flush()
    return call


async def tool_to_out(db: AsyncSession, call: AgentToolCall) -> ToolCallOut:
    action = await db.get(GovernedAction, call.action_id)
    assert action is not None
    return ToolCallOut(
        id=call.id,
        action=await action_to_out(db, action),
        agent_run_id=call.requested_by_agent_run_id,
        tool_name=call.tool_name,
        arguments=call.arguments_json,
        policy_mode=call.policy_mode,
        policy_reason=call.policy_reason,
        risk_level=call.risk_level,
        status=call.status,
        output=call.execution_output,
        error=call.execution_error,
    )
