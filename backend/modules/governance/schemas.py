from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class OperationalAuditOut(BaseModel):
    id: str
    org_id: int | None
    actor_user_id: int | None
    action: str
    resource_type: str
    resource_id: str | None
    outcome: str
    source: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime


class OperationalAuditSearchOut(BaseModel):
    events: list[OperationalAuditOut]
    limit: int


class GovernedActionOut(BaseModel):
    id: str
    org_id: int | None
    domain: str
    subject_type: str
    subject_id: str
    action_kind: str
    state: str
    recommendation: dict[str, Any]
    observation_refs: list[Any]
    evidence_refs: list[Any]
    model_version: str | None
    uncertainty: dict[str, Any]
    operational_rule: dict[str, Any]
    risk_level: str
    requires_approval: bool
    payload_checksum: str
    reviewed_by_user_id: int | None
    review_reason: str | None
    execution_result: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    events: list[dict[str, Any]] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class ActionReviewIn(BaseModel):
    decision: Literal["approve", "reject"]
    reason: str = Field(min_length=3, max_length=2000)
    payload_checksum: str = Field(min_length=64, max_length=64)


class ToolCallCreateIn(BaseModel):
    agent_run_id: int | None = None
    tool_name: str = Field(min_length=1, max_length=96)
    arguments: dict[str, Any] = Field(default_factory=dict)
    risk_level: Literal["low", "medium", "high", "critical"] | None = None


class DomainRecommendationCreateIn(BaseModel):
    domain: Literal["property_patrol", "warehouse"]
    subject_id: str = Field(min_length=1, max_length=128)
    recommendation: dict[str, Any]
    action_kind: str = Field(min_length=1, max_length=96)
    risk_level: Literal["low", "medium", "high", "critical"] = "medium"


class ToolExecutionIn(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=160)


class ToolResultIn(BaseModel):
    status: Literal["succeeded", "failed"]
    result: dict[str, Any] = Field(default_factory=dict)
    error: str | None = Field(default=None, max_length=4000)


class ToolCallOut(BaseModel):
    id: str
    action: GovernedActionOut
    agent_run_id: int | None
    tool_name: str
    arguments: dict[str, Any]
    policy_mode: str
    policy_reason: str
    risk_level: str
    status: str
    output: dict[str, Any]
    error: str | None


class EvaluationDatasetCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    version: int = Field(default=1, ge=1)
    description: str | None = Field(default=None, max_length=4000)
    production_profile_id: str | None = Field(default=None, max_length=128)
    candidate_profile_id: str | None = Field(default=None, max_length=128)


class EvaluationItemCreateIn(BaseModel):
    agent_run_id: int
    variant: Literal["production", "candidate"]


class EvaluationReviewIn(BaseModel):
    human_score: float = Field(ge=1, le=5)
    correction: dict[str, Any] = Field(default_factory=dict)
    policy_violation: bool = False
    execution_result: dict[str, Any] = Field(default_factory=dict)
    note: str | None = Field(default=None, max_length=4000)
