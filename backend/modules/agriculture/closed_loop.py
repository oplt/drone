"""Governed closed-loop stages with fail-safe digital execution only."""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

CLOSED_LOOP_VERSION = "closed_loop.v1"
PHYSICAL_MARKERS = (
    "drone.",
    "command.execute",
    "spray",
    "actuate",
    "dispense",
    "safety.disable",
)
DIGITAL_KINDS = (
    "agriculture.inspection_proposal",
    "agriculture.intervention_proposal",
    "agriculture.export_proposal",
)


def _attr(row: Any, name: str, default: Any = None) -> Any:
    if isinstance(row, dict):
        return row.get(name, default)
    return getattr(row, name, default)


def is_physical_action(action_kind: str | None) -> bool:
    kind = str(action_kind or "").lower()
    return any(marker in kind for marker in PHYSICAL_MARKERS)


def digital_execution_allowed(action_kind: str | None, state: str | None) -> tuple[bool, str]:
    if is_physical_action(action_kind):
        return False, "physical_actuation_denied"
    if state != "approved":
        return False, "approval_required"
    if action_kind and not str(action_kind).startswith("agriculture."):
        return False, "unsupported_action_kind"
    if action_kind and action_kind not in DIGITAL_KINDS:
        return False, "unsupported_action_kind"
    return True, "digital_record"


def _stage(stage_id: str, status: str, **extra: Any) -> dict[str, Any]:
    return {"id": stage_id, "status": status, **extra}


def build_closed_loop(
    *,
    field_id: int,
    verified_finding_count: int,
    proposals: list[Any],
    learning_summary: dict[str, Any],
    intervention_outcomes: list[Any],
) -> dict[str, Any]:
    pending = [row for row in proposals if _attr(row, "state") == "pending_approval"]
    approved = [
        row
        for row in proposals
        if _attr(row, "state") in {"approved", "executing", "succeeded"}
    ]
    executed = [row for row in proposals if _attr(row, "state") == "succeeded"]
    monitored = [
        row
        for row in intervention_outcomes
        if _attr(row, "outcome") not in {None, "insufficient_followup"}
    ]
    learning_count = sum(int(learning_summary.get(key) or 0) for key in ("helped", "not_helped"))
    stages = [
        _stage(
            "observation",
            "ready" if verified_finding_count else "waiting",
            verified_finding_count=verified_finding_count,
        ),
        _stage(
            "verified_finding",
            "ready" if verified_finding_count else "waiting",
            count=verified_finding_count,
        ),
        _stage("proposal", "ready" if proposals else "waiting", count=len(proposals)),
        _stage(
            "approval",
            "ready" if approved else ("waiting" if pending else "idle"),
            pending=len(pending),
            approved=len(approved),
        ),
        _stage(
            "execution",
            "ready" if executed else ("waiting" if approved else "idle"),
            succeeded=len(executed),
            physical_actuation=False,
        ),
        _stage(
            "outcome_monitoring",
            "ready" if monitored else "waiting",
            count=len(monitored),
        ),
        _stage(
            "learning",
            "ready" if learning_count else "waiting",
            summary=dict(learning_summary),
        ),
    ]
    return {
        "field_id": field_id,
        "methodology_version": CLOSED_LOOP_VERSION,
        "stages": stages,
        "proposals": [
            {
                "id": _attr(row, "id"),
                "action_kind": _attr(row, "action_kind"),
                "state": _attr(row, "state"),
                "risk_level": _attr(row, "risk_level"),
                "physical_actuation": False,
                "execution_allowed": digital_execution_allowed(
                    _attr(row, "action_kind"), _attr(row, "state")
                )[0],
            }
            for row in proposals
        ],
        "fail_safe": {
            "physical_actuation": False,
            "drone_command_execute": False,
            "requires_human_approval": True,
            "execution_mode": "digital_record",
        },
        "uncertainty": {
            "not_agronomic_diagnosis": True,
            "not_causal_proof": True,
            "physical_world_not_actuated": True,
        },
    }


async def collect_closed_loop(
    db: AsyncSession,
    *,
    field_id: int,
    org_user: Any,
) -> dict[str, Any]:
    from sqlalchemy import func, select

    from backend.modules.agriculture.models import AgricultureObservation
    from backend.modules.agriculture.outcome_learning import collect_field_learning_inputs

    learning = await collect_field_learning_inputs(
        db, field_id=field_id, org_user=org_user
    )
    verified = int(
        await db.scalar(
            select(func.count())
            .select_from(AgricultureObservation)
            .where(
                AgricultureObservation.field_id == field_id,
                AgricultureObservation.review_state.in_(["confirmed", "relabelled"]),
                AgricultureObservation.merged_into_id.is_(None),
            )
        )
        or 0
    )
    return build_closed_loop(
        field_id=field_id,
        verified_finding_count=verified,
        proposals=list(learning.get("governed_actions") or []),
        learning_summary=dict(learning.get("summary") or {}),
        intervention_outcomes=list(learning.get("intervention_outcomes") or []),
    )


def execution_result_for(action_kind: str) -> dict[str, Any]:
    return {
        "execution_mode": "digital_record",
        "physical_actuation": False,
        "drone_command_execute": False,
        "action_kind": action_kind,
        "authorized_out_of_band": action_kind
        == "agriculture.intervention_proposal",
    }


async def execute_closed_loop_action(
    db: AsyncSession,
    *,
    action_id: str,
    org_user: Any,
) -> dict[str, Any]:
    from datetime import UTC, datetime

    from fastapi import HTTPException

    from backend.modules.governance.action_service import get_action, transition_action
    from backend.modules.governance.audit_service import record_operational_audit

    action = await get_action(
        db, action_id=action_id, org_user=org_user, for_update=True
    )
    if action.domain != "agriculture":
        raise HTTPException(status_code=404, detail="Governed action not found")
    if action.state == "succeeded" and (action.execution_result or {}).get(
        "execution_mode"
    ) == "digital_record":
        return {
            "id": action.id,
            "state": action.state,
            "execution_result": action.execution_result,
            "physical_actuation": False,
        }
    allowed, reason = digital_execution_allowed(action.action_kind, action.state)
    if not allowed:
        raise HTTPException(
            status_code=409,
            detail={"code": "CLOSED_LOOP_FAIL_SAFE", "reason": reason},
        )
    now = datetime.now(UTC)
    transition_action(
        db,
        action,
        event_type="closed_loop.executing",
        to_state="executing",
        actor_user_id=org_user.user.id,
        reason="digital_record_only",
    )
    action.execution_result = execution_result_for(action.action_kind)
    action.executed_at = now
    action.execution_idempotency_key = action.execution_idempotency_key or (
        f"agri-closed-loop:{action.id}"
    )
    transition_action(
        db,
        action,
        event_type="closed_loop.succeeded",
        to_state="succeeded",
        actor_user_id=org_user.user.id,
        reason="digital_record_only",
        details=action.execution_result,
    )
    record_operational_audit(
        db,
        org_id=action.org_id,
        actor_user_id=org_user.user.id,
        action="agriculture.closed_loop.executed",
        resource_type="governed_action",
        resource_id=action.id,
        outcome="success",
        metadata={"physical_actuation": False, "execution_mode": "digital_record"},
    )
    await db.flush()
    return {
        "id": action.id,
        "state": action.state,
        "execution_result": action.execution_result,
        "physical_actuation": False,
    }
