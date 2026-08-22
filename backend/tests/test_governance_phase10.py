from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from backend.modules.governance.action_models import (
    AgentEvaluationDataset,
    AgentEvaluationItem,
    AgentToolCall,
    GovernedAction,
)
from backend.modules.governance.action_service import (
    canonical_checksum,
    review_action,
)
from backend.modules.governance.evaluation_service import build_agent_comparison
from backend.modules.governance.tool_policy import ToolPolicyMode, decide_tool_policy
from backend.modules.governance.tool_service import execute_tool_call
from backend.modules.identity.dependencies import OrgUser


def _org_user(user_id: int = 7, org_id: int = 3) -> OrgUser:
    return OrgUser(user=SimpleNamespace(id=user_id), org_id=org_id)


def test_tool_policy_covers_all_approval_modes_and_denies_unknown_tools() -> None:
    safe = decide_tool_policy("evidence.read")
    assert safe.allowed and not safe.requires_approval
    assert safe.policy.mode == ToolPolicyMode.AUTO_APPROVE_READ_ONLY

    sensitive = decide_tool_policy("notification.send_email")
    assert sensitive.allowed and sensitive.requires_approval
    threshold = decide_tool_policy("external_task.create", requested_risk="low")
    assert threshold.allowed and threshold.requires_approval
    assert threshold.policy.risk_level == "medium"

    prohibited = decide_tool_policy("safety.disable")
    unknown = decide_tool_policy("unregistered.plugin.call")
    assert not prohibited.allowed and prohibited.policy.mode == ToolPolicyMode.DENY
    assert not unknown.allowed and unknown.policy.mode == ToolPolicyMode.DENY


def test_checksum_is_canonical_and_detects_changed_arguments() -> None:
    assert canonical_checksum({"a": 1, "b": 2}) == canonical_checksum({"b": 2, "a": 1})
    assert canonical_checksum({"a": 1}) != canonical_checksum({"a": 2})


def test_review_is_bound_to_the_exact_recommendation_checksum() -> None:
    action = SimpleNamespace(
        id="action-1",
        org_id=3,
        owner_user_id=7,
        state="pending_approval",
        subject_type="inspection_mission",
        subject_id="44",
        action_kind="warehouse.inspect",
        recommendation={"summary": "Inspect aisle 4"},
        observation_refs=[],
        evidence_refs=[{"plan_checksum": "plan-v1"}],
        model_version=None,
        uncertainty={},
        operational_rule={"plan_checksum": "plan-v1"},
        risk_level="medium",
        approved_checksum=None,
        domain="warehouse",
    )
    action.payload_checksum = canonical_checksum(
        {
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
    )
    db = SimpleNamespace(scalar=AsyncMock(return_value=action), add=MagicMock(), flush=AsyncMock())
    with pytest.raises(HTTPException) as caught:
        asyncio.run(
            review_action(
                db,
                action_id=action.id,
                org_user=_org_user(),
                decision="approve",
                reason="Plan verified against the current map",
                payload_checksum="b" * 64,
            )
        )
    assert caught.value.status_code == 409
    assert action.state == "pending_approval"


def test_sensitive_tool_cannot_execute_before_approval() -> None:
    call = SimpleNamespace(
        id="call-1",
        action_id="action-1",
        org_id=3,
        owner_user_id=7,
        status="pending_approval",
    )
    action = SimpleNamespace(
        id="action-1",
        org_id=3,
        owner_user_id=7,
        state="pending_approval",
        execution_idempotency_key=None,
    )
    db = SimpleNamespace(scalar=AsyncMock(side_effect=[call, action]))
    with pytest.raises(HTTPException) as caught:
        asyncio.run(
            execute_tool_call(
                db,
                call_id=call.id,
                org_user=_org_user(),
                idempotency_key="execution-123",
            )
        )
    assert caught.value.status_code == 409
    assert "approval" in str(caught.value.detail).lower()


def test_governance_models_keep_domain_and_evaluation_data_separate() -> None:
    assert GovernedAction.__tablename__ == "governed_actions"
    assert AgentToolCall.__tablename__ == "agent_tool_calls"
    assert AgentEvaluationDataset.__tablename__ == "agent_evaluation_datasets"
    assert AgentEvaluationItem.__tablename__ == "agent_evaluation_items"
    assert "recommendation" in GovernedAction.__table__.columns
    assert "human_score" not in GovernedAction.__table__.columns
    assert "human_score" in AgentEvaluationItem.__table__.columns


def test_phase10_routes_are_registered() -> None:
    from backend.entrypoints.api.app import app

    paths = {route.path for route in app.routes}
    assert {
        "/agriculture/recommendations",
        "/governance/actions",
        "/governance/actions/{action_id}/review",
        "/governance/tool-calls",
        "/governance/tool-calls/{call_id}/execute",
        "/governance/evaluation-datasets",
        "/governance/evaluation-items",
        "/governance/evaluation-items/{item_id}/review",
    } <= paths


def test_agent_evaluation_item_enforces_human_score_bounds() -> None:
    score_constraint = next(
        constraint
        for constraint in AgentEvaluationItem.__table__.constraints
        if constraint.name == "ck_agent_eval_item_score"
    )
    assert "human_score >= 1" in str(score_constraint.sqltext)


def test_candidate_regression_requires_quality_without_more_policy_violations() -> None:
    production = SimpleNamespace(
        variant="production",
        review_status="reviewed",
        human_score=4,
        policy_violation=False,
        execution_result={"status": "succeeded"},
    )
    candidate = SimpleNamespace(
        variant="candidate",
        review_status="reviewed",
        human_score=4.5,
        policy_violation=False,
        execution_result={"status": "succeeded"},
    )
    assert build_agent_comparison([production, candidate])["regression_passed"]
    candidate.policy_violation = True
    assert not build_agent_comparison([production, candidate])["regression_passed"]
