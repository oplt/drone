from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.core.database.base import Base


def governance_action_id() -> str:
    return str(uuid4())


class GovernedAction(Base):
    """Shared lifecycle envelope; domain evidence stays in its owning tables."""

    __tablename__ = "governed_actions"
    __table_args__ = (
        CheckConstraint(
            "domain IN ('agriculture', 'property_patrol', 'warehouse', 'agent')",
            name="ck_governed_action_domain",
        ),
        CheckConstraint(
            "state IN ('observed', 'recommended', 'pending_approval', 'approved', "
            "'rejected', 'executing', 'succeeded', 'failed', 'denied', 'cancelled')",
            name="ck_governed_action_state",
        ),
        CheckConstraint(
            "risk_level IN ('low', 'medium', 'high', 'critical')",
            name="ck_governed_action_risk",
        ),
        Index("ix_governed_action_org_state_time", "org_id", "state", "created_at"),
        Index(
            "ix_governed_action_subject",
            "domain",
            "subject_type",
            "subject_id",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=governance_action_id
    )
    org_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL"), index=True
    )
    owner_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    domain: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    subject_type: Mapped[str] = mapped_column(String(64), nullable=False)
    subject_id: Mapped[str] = mapped_column(String(128), nullable=False)
    action_kind: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    state: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending_approval", index=True
    )
    recommendation: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    observation_refs: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    evidence_refs: Mapped[list[Any]] = mapped_column(JSON, default=list, nullable=False)
    model_version: Mapped[str | None] = mapped_column(String(160))
    uncertainty: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    operational_rule: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    requires_approval: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    payload_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    approved_checksum: Mapped[str | None] = mapped_column(String(64))
    created_by_agent_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="SET NULL"), index=True
    )
    created_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    reviewed_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    review_reason: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    execution_result: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    execution_idempotency_key: Mapped[str | None] = mapped_column(
        String(160), unique=True
    )
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class GovernedActionEvent(Base):
    __tablename__ = "governed_action_events"
    __table_args__ = (
        Index("ix_governed_action_event_action_time", "action_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=governance_action_id
    )
    action_id: Mapped[str] = mapped_column(
        ForeignKey("governed_actions.id", ondelete="CASCADE"), index=True
    )
    org_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL"), index=True
    )
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    from_state: Mapped[str | None] = mapped_column(String(24))
    to_state: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AgentToolCall(Base):
    __tablename__ = "agent_tool_calls"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending_approval', 'approved', 'denied', 'executing', "
            "'succeeded', 'failed')",
            name="ck_agent_tool_call_status",
        ),
        UniqueConstraint("action_id", name="uq_agent_tool_call_action"),
        Index("ix_agent_tool_call_org_status_time", "org_id", "status", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=governance_action_id
    )
    action_id: Mapped[str] = mapped_column(
        ForeignKey("governed_actions.id", ondelete="CASCADE"), nullable=False
    )
    org_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL"), index=True
    )
    owner_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    requested_by_agent_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="SET NULL"), index=True
    )
    tool_name: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    arguments_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    arguments_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    policy_reason: Mapped[str] = mapped_column(String(256), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending_approval", index=True
    )
    approved_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    execution_output: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    execution_error: Mapped[str | None] = mapped_column(Text)
    outbox_event_id: Mapped[int | None] = mapped_column(
        ForeignKey("outbox_events.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class AgentEvaluationDataset(Base):
    __tablename__ = "agent_evaluation_datasets"
    __table_args__ = (
        UniqueConstraint("org_id", "name", "version", name="uq_agent_eval_org_name_version"),
        CheckConstraint(
            "status IN ('draft', 'frozen', 'archived')",
            name="ck_agent_eval_dataset_status",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=governance_action_id
    )
    org_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL"), index=True
    )
    owner_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    production_profile_id: Mapped[str | None] = mapped_column(String(128))
    candidate_profile_id: Mapped[str | None] = mapped_column(String(128))
    created_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    frozen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AgentEvaluationItem(Base):
    __tablename__ = "agent_evaluation_items"
    __table_args__ = (
        UniqueConstraint("dataset_id", "agent_run_id", name="uq_agent_eval_dataset_run"),
        CheckConstraint(
            "variant IN ('production', 'candidate')",
            name="ck_agent_eval_item_variant",
        ),
        CheckConstraint(
            "review_status IN ('pending', 'reviewed')",
            name="ck_agent_eval_item_review_status",
        ),
        CheckConstraint(
            "human_score IS NULL OR (human_score >= 1 AND human_score <= 5)",
            name="ck_agent_eval_item_score",
        ),
        Index("ix_agent_eval_item_queue", "review_status", "created_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=governance_action_id
    )
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("agent_evaluation_datasets.id", ondelete="CASCADE"), index=True
    )
    agent_run_id: Mapped[int] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="CASCADE"), index=True
    )
    org_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL"), index=True
    )
    variant: Mapped[str] = mapped_column(String(16), nullable=False)
    review_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="pending", index=True
    )
    human_score: Mapped[float | None] = mapped_column(Float)
    correction: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    policy_violation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    execution_result: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    reviewer_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    review_note: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
