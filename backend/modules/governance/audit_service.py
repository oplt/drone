from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import false, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.agents.models import AgentRun
from backend.modules.agriculture.p5_models import AgricultureGovernanceAudit
from backend.modules.agriculture.temporal.models import AgricultureReviewAudit
from backend.modules.governance.models import OperationalAuditEvent
from backend.modules.governance.schemas import OperationalAuditOut
from backend.modules.platform.identity.models import AuthAuditLog
from backend.modules.workflow_events.models import WorkflowEvent


def record_operational_audit(
    db: AsyncSession,
    *,
    org_id: int | None,
    actor_user_id: int | None,
    action: str,
    resource_type: str,
    resource_id: str | int | None = None,
    outcome: str = "success",
    source: str = "platform",
    metadata: dict[str, Any] | None = None,
) -> OperationalAuditEvent:
    event = OperationalAuditEvent(
        org_id=org_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        outcome=outcome,
        source=source,
        metadata_json=metadata or {},
    )
    db.add(event)
    return event


def _matches(
    event: OperationalAuditOut,
    *,
    org_id: int | None,
    user_id: int | None,
    action: str | None,
    resource_type: str | None,
    occurred_from: datetime | None,
    occurred_to: datetime | None,
    outcome: str | None,
) -> bool:
    event_time = _utc(event.occurred_at)
    start_time = _utc(occurred_from) if occurred_from is not None else None
    end_time = _utc(occurred_to) if occurred_to is not None else None
    return not (
        (org_id is not None and event.org_id != org_id)
        or (user_id is not None and event.actor_user_id != user_id)
        or (action is not None and event.action != action)
        or (resource_type is not None and event.resource_type != resource_type)
        or (start_time is not None and event_time < start_time)
        or (end_time is not None and event_time > end_time)
        or (outcome is not None and event.outcome != outcome)
    )


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


async def search_operational_audit(
    db: AsyncSession,
    *,
    org_id: int | None = None,
    user_id: int | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    occurred_from: datetime | None = None,
    occurred_to: datetime | None = None,
    outcome: str | None = None,
    limit: int = 100,
) -> list[OperationalAuditOut]:
    """Merge canonical and legacy audit sources into one bounded timeline."""
    occurred_from = _utc(occurred_from) if occurred_from is not None else None
    occurred_to = _utc(occurred_to) if occurred_to is not None else None
    candidate_limit = limit

    canonical_stmt = select(OperationalAuditEvent)
    if org_id is not None:
        canonical_stmt = canonical_stmt.where(OperationalAuditEvent.org_id == org_id)
    if user_id is not None:
        canonical_stmt = canonical_stmt.where(OperationalAuditEvent.actor_user_id == user_id)
    if action is not None:
        canonical_stmt = canonical_stmt.where(OperationalAuditEvent.action == action)
    if resource_type is not None:
        canonical_stmt = canonical_stmt.where(
            OperationalAuditEvent.resource_type == resource_type
        )
    if occurred_from is not None:
        canonical_stmt = canonical_stmt.where(
            OperationalAuditEvent.occurred_at >= occurred_from
        )
    if occurred_to is not None:
        canonical_stmt = canonical_stmt.where(OperationalAuditEvent.occurred_at <= occurred_to)
    if outcome is not None:
        canonical_stmt = canonical_stmt.where(OperationalAuditEvent.outcome == outcome)
    canonical = list(
        await db.scalars(
            canonical_stmt.order_by(OperationalAuditEvent.occurred_at.desc()).limit(
                candidate_limit
            )
        )
    )

    auth_stmt = select(AuthAuditLog)
    if org_id is not None:
        auth_stmt = auth_stmt.where(AuthAuditLog.org_id == org_id)
    if user_id is not None:
        auth_stmt = auth_stmt.where(AuthAuditLog.user_id == user_id)
    if action is not None:
        auth_stmt = auth_stmt.where(
            AuthAuditLog.event == action.removeprefix("auth.")
            if action.startswith("auth.")
            else false()
        )
    if resource_type is not None and resource_type != "authentication":
        auth_stmt = auth_stmt.where(false())
    if occurred_from is not None:
        auth_stmt = auth_stmt.where(AuthAuditLog.created_at >= occurred_from)
    if occurred_to is not None:
        auth_stmt = auth_stmt.where(AuthAuditLog.created_at <= occurred_to)
    if outcome == "failure":
        auth_stmt = auth_stmt.where(AuthAuditLog.event.contains("failed"))
    elif outcome == "success":
        auth_stmt = auth_stmt.where(~AuthAuditLog.event.contains("failed"))
    elif outcome == "denied":
        auth_stmt = auth_stmt.where(false())
    auth = list(
        await db.scalars(
            auth_stmt.order_by(AuthAuditLog.created_at.desc()).limit(candidate_limit)
        )
    )

    workflow_stmt = select(WorkflowEvent)
    if org_id is not None:
        workflow_stmt = workflow_stmt.where(WorkflowEvent.org_id == org_id)
    if user_id is not None:
        workflow_stmt = workflow_stmt.where(WorkflowEvent.user_id == user_id)
    if action is not None:
        workflow_stmt = workflow_stmt.where(WorkflowEvent.event_type == action)
    if resource_type is not None:
        workflow_stmt = workflow_stmt.where(WorkflowEvent.domain == resource_type)
    if occurred_from is not None:
        workflow_stmt = workflow_stmt.where(WorkflowEvent.created_at >= occurred_from)
    if occurred_to is not None:
        workflow_stmt = workflow_stmt.where(WorkflowEvent.created_at <= occurred_to)
    if outcome == "failure":
        workflow_stmt = workflow_stmt.where(WorkflowEvent.event_type.endswith(".failed"))
    elif outcome == "success":
        workflow_stmt = workflow_stmt.where(~WorkflowEvent.event_type.endswith(".failed"))
    elif outcome == "denied":
        workflow_stmt = workflow_stmt.where(false())
    workflow = list(
        await db.scalars(
            workflow_stmt.order_by(WorkflowEvent.created_at.desc()).limit(candidate_limit)
        )
    )

    review_stmt = select(AgricultureReviewAudit)
    if org_id is not None:
        review_stmt = review_stmt.where(AgricultureReviewAudit.org_id == org_id)
    if user_id is not None:
        review_stmt = review_stmt.where(AgricultureReviewAudit.actor_user_id == user_id)
    if action is not None:
        review_stmt = review_stmt.where(
            AgricultureReviewAudit.action == action.removeprefix("finding.")
            if action.startswith("finding.")
            else false()
        )
    if resource_type is not None and resource_type != "agriculture_observation":
        review_stmt = review_stmt.where(false())
    if occurred_from is not None:
        review_stmt = review_stmt.where(AgricultureReviewAudit.created_at >= occurred_from)
    if occurred_to is not None:
        review_stmt = review_stmt.where(AgricultureReviewAudit.created_at <= occurred_to)
    if outcome is not None and outcome != "success":
        review_stmt = review_stmt.where(false())
    reviews = list(
        await db.scalars(
            review_stmt.order_by(AgricultureReviewAudit.created_at.desc()).limit(candidate_limit)
        )
    )

    governance_stmt = select(AgricultureGovernanceAudit)
    if org_id is not None:
        governance_stmt = governance_stmt.where(AgricultureGovernanceAudit.org_id == org_id)
    if user_id is not None:
        governance_stmt = governance_stmt.where(
            AgricultureGovernanceAudit.actor_user_id == user_id
        )
    if action is not None:
        entity_type, separator, entity_action = action.partition(".")
        governance_stmt = governance_stmt.where(
            AgricultureGovernanceAudit.entity_type == entity_type,
            AgricultureGovernanceAudit.action == entity_action,
        ) if separator else governance_stmt.where(false())
    if resource_type is not None:
        governance_stmt = governance_stmt.where(
            AgricultureGovernanceAudit.entity_type == resource_type
        )
    if occurred_from is not None:
        governance_stmt = governance_stmt.where(
            AgricultureGovernanceAudit.created_at >= occurred_from
        )
    if occurred_to is not None:
        governance_stmt = governance_stmt.where(
            AgricultureGovernanceAudit.created_at <= occurred_to
        )
    if outcome is not None and outcome != "success":
        governance_stmt = governance_stmt.where(false())
    governance = list(
        await db.scalars(
            governance_stmt.order_by(AgricultureGovernanceAudit.created_at.desc()).limit(
                candidate_limit
            )
        )
    )

    agent_stmt = select(AgentRun)
    if org_id is not None:
        agent_stmt = agent_stmt.where(AgentRun.org_id == org_id)
    if user_id is not None:
        agent_stmt = agent_stmt.where(AgentRun.user_id == user_id)
    if action is not None and action != "agent.executed":
        agent_stmt = agent_stmt.where(false())
    if resource_type is not None and resource_type != "agent_run":
        agent_stmt = agent_stmt.where(false())
    if occurred_from is not None:
        agent_stmt = agent_stmt.where(AgentRun.created_at >= occurred_from)
    if occurred_to is not None:
        agent_stmt = agent_stmt.where(AgentRun.created_at <= occurred_to)
    if outcome == "success":
        agent_stmt = agent_stmt.where(AgentRun.status == "ok")
    elif outcome == "failure":
        agent_stmt = agent_stmt.where(AgentRun.status != "ok")
    elif outcome == "denied":
        agent_stmt = agent_stmt.where(false())
    agents = list(
        await db.scalars(
            agent_stmt.order_by(AgentRun.created_at.desc()).limit(candidate_limit)
        )
    )

    events = [
        OperationalAuditOut(
            id=item.id,
            org_id=item.org_id,
            actor_user_id=item.actor_user_id,
            action=item.action,
            resource_type=item.resource_type,
            resource_id=item.resource_id,
            outcome=item.outcome,
            source=item.source,
            metadata=item.metadata_json or {},
            occurred_at=item.occurred_at,
        )
        for item in canonical
    ]
    events.extend(
        OperationalAuditOut(
            id=f"auth:{item.id}",
            org_id=item.org_id,
            actor_user_id=item.user_id,
            action=f"auth.{item.event}",
            resource_type="authentication",
            resource_id=str(item.user_id) if item.user_id is not None else None,
            outcome="failure" if "failed" in item.event else "success",
            source="auth_audit",
            metadata={},
            occurred_at=item.created_at,
        )
        for item in auth
    )
    events.extend(
        OperationalAuditOut(
            id=f"workflow:{item.id}",
            org_id=item.org_id,
            actor_user_id=item.user_id,
            action=item.event_type,
            resource_type=item.domain,
            resource_id=item.subject_id,
            outcome=("failure" if item.event_type.endswith(".failed") else "success"),
            source="workflow_event",
            metadata=item.payload or {},
            occurred_at=item.created_at,
        )
        for item in workflow
    )
    events.extend(
        OperationalAuditOut(
            id=f"review:{item.id}",
            org_id=item.org_id,
            actor_user_id=item.actor_user_id,
            action=f"finding.{item.action}",
            resource_type="agriculture_observation",
            resource_id=item.observation_id,
            outcome="success",
            source="agriculture_review",
            metadata={"from_state": item.from_state, "to_state": item.to_state},
            occurred_at=item.created_at,
        )
        for item in reviews
    )
    events.extend(
        OperationalAuditOut(
            id=f"governance:{item.id}",
            org_id=item.org_id,
            actor_user_id=item.actor_user_id,
            action=f"{item.entity_type}.{item.action}",
            resource_type=item.entity_type,
            resource_id=item.entity_id,
            outcome="success",
            source="agriculture_governance",
            metadata={"from_status": item.from_status, "to_status": item.to_status},
            occurred_at=item.created_at,
        )
        for item in governance
    )
    events.extend(
        OperationalAuditOut(
            id=f"agent:{item.id}",
            org_id=item.org_id,
            actor_user_id=item.user_id,
            action="agent.executed",
            resource_type="agent_run",
            resource_id=str(item.id),
            outcome="success" if item.status == "ok" else "failure",
            source="agent_run",
            metadata={"agent_id": item.agent_id, "phase": item.phase},
            occurred_at=item.created_at,
        )
        for item in agents
    )
    filtered = [
        event
        for event in events
        if _matches(
            event,
            org_id=org_id,
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            occurred_from=occurred_from,
            occurred_to=occurred_to,
            outcome=outcome,
        )
    ]
    filtered.sort(key=lambda item: item.occurred_at, reverse=True)
    return filtered[:limit]
