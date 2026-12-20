"""Join intervention follow-up, field outcomes, and governed actions."""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

LEARNING_VERSION = "outcome_learning.v1"
AUTHORIZED_STATES = frozenset({"approved", "executing", "succeeded"})
MODEL_ERROR_STATUSES = frozenset({"false_positive"})
TREATED_STATUSES = frozenset({"treated"})
HELPED_ZONE = frozenset({"improved"})
NOT_HELPED_ZONE = frozenset({"worsened"})


def _attr(row: Any, name: str, default: Any = None) -> Any:
    if isinstance(row, dict):
        return row.get(name, default)
    return getattr(row, name, default)


def authorized_intervention(*, action_state: str | None, field_status: str | None) -> bool:
    if field_status in TREATED_STATUSES:
        return True
    return action_state in AUTHORIZED_STATES


def classify_signal(
    *,
    zone_outcome: str | None,
    field_status: str | None,
    action_state: str | None,
) -> str:
    if field_status in MODEL_ERROR_STATUSES:
        return "model_error"
    if not authorized_intervention(action_state=action_state, field_status=field_status):
        return "inconclusive"
    if zone_outcome in HELPED_ZONE:
        return "helped"
    if zone_outcome in NOT_HELPED_ZONE:
        return "not_helped"
    return "inconclusive"


def _latest_outcome(rows: list[Any]) -> Any | None:
    if not rows:
        return None
    return max(rows, key=lambda row: str(_attr(row, "created_at") or ""))


def _action_for_findings(actions: list[Any], finding_ids: set[str]) -> Any | None:
    matches: list[Any] = []
    for action in actions:
        refs = _attr(action, "observation_refs", []) or []
        ids = {
            str(item.get("finding_id"))
            for item in refs
            if isinstance(item, dict) and item.get("finding_id")
        }
        if ids & finding_ids:
            matches.append(action)
    if not matches:
        return None
    return max(matches, key=lambda row: str(_attr(row, "created_at") or ""))


def build_learning(
    *,
    field_id: int,
    intervention_outcomes: list[Any],
    field_outcomes: list[Any],
    actions: list[Any],
) -> dict[str, Any]:
    by_observation: dict[str, list[Any]] = {}
    for row in field_outcomes:
        observation_id = str(_attr(row, "observation_id") or "")
        if observation_id:
            by_observation.setdefault(observation_id, []).append(row)

    rows: list[dict[str, Any]] = []
    for zone in intervention_outcomes:
        provenance = dict(_attr(zone, "provenance", {}) or {})
        observation_ids = [
            str(item) for item in provenance.get("source_observation_ids") or []
        ]
        linked_outcomes = [
            item
            for observation_id in observation_ids
            for item in by_observation.get(observation_id, [])
        ]
        latest = _latest_outcome(linked_outcomes)
        action = _action_for_findings(actions, set(observation_ids))
        field_status = _attr(latest, "outcome_status") if latest is not None else None
        action_state = _attr(action, "state") if action is not None else None
        signal = classify_signal(
            zone_outcome=_attr(zone, "outcome"),
            field_status=field_status,
            action_state=action_state,
        )
        rows.append(
            {
                "zone_id": _attr(zone, "zone_id"),
                "name": _attr(zone, "name"),
                "family": _attr(zone, "family"),
                "zone_outcome": _attr(zone, "outcome"),
                "signal": signal,
                "observation_ids": observation_ids,
                "field_outcome_status": field_status,
                "action_id": _attr(action, "id") if action is not None else None,
                "action_state": action_state,
                "action_kind": _attr(action, "action_kind") if action is not None else None,
                "follow_up_flight_id": _attr(zone, "follow_up_flight_id"),
                "enqueue_active_learning": signal in {"not_helped", "model_error"},
                "uncertainty": {
                    "not_causal_proof": True,
                    "not_agronomic_diagnosis": True,
                    "auto_retrain": False,
                    **dict(_attr(zone, "uncertainty", {}) or {}),
                },
            }
        )

    counts = {"helped": 0, "not_helped": 0, "inconclusive": 0, "model_error": 0}
    for row in rows:
        counts[str(row["signal"])] = counts.get(str(row["signal"]), 0) + 1
    return {
        "field_id": field_id,
        "methodology_version": LEARNING_VERSION,
        "summary": counts,
        "rows": rows,
        "feedback": {
            "auto_retrain": False,
            "active_learning_candidates": [],
            "never_activates_models": True,
        },
        "uncertainty": {
            "not_causal_proof": True,
            "not_agronomic_diagnosis": True,
            "auto_retrain": False,
        },
    }


async def collect_field_learning_inputs(
    db: AsyncSession,
    *,
    field_id: int,
    org_user: Any,
    min_quality_score: float = 0.6,
) -> dict[str, Any]:
    from sqlalchemy import select

    from backend.modules.agriculture.fields.field_evolution_build import (
        agriculture_field_evolution_service,
    )
    from backend.modules.agriculture.p5_models import AgricultureFieldOutcome
    from backend.modules.governance.action_models import GovernedAction
    from backend.modules.governance.action_service import scope_clause

    evolution = await agriculture_field_evolution_service.for_field(
        db,
        field_id=field_id,
        user=org_user.user,
        min_quality_score=min_quality_score,
    )
    field_outcomes = list(
        (
            await db.scalars(
                select(AgricultureFieldOutcome)
                .where(AgricultureFieldOutcome.field_id == field_id)
                .order_by(AgricultureFieldOutcome.created_at.asc())
            )
        ).all()
    )
    run_ids = {
        str(point.get("run_id"))
        for family in evolution.get("families") or []
        for point in family.get("series") or []
        if point.get("run_id")
    }
    actions: list[Any] = []
    if run_ids:
        actions = list(
            (
                await db.scalars(
                    select(GovernedAction).where(
                        scope_clause(GovernedAction, org_user),
                        GovernedAction.domain == "agriculture",
                        GovernedAction.subject_type == "analysis_run",
                        GovernedAction.subject_id.in_(run_ids),
                    )
                )
            ).all()
        )
    payload = build_learning(
        field_id=field_id,
        intervention_outcomes=list(evolution.get("intervention_outcomes") or []),
        field_outcomes=field_outcomes,
        actions=actions,
    )
    payload["evolution_methodology"] = evolution.get("methodology_version")
    payload["intervention_outcomes"] = list(evolution.get("intervention_outcomes") or [])
    payload["governed_actions"] = [
        {
            "id": action.id,
            "action_kind": action.action_kind,
            "state": action.state,
            "risk_level": action.risk_level,
        }
        for action in actions
    ]
    return payload


async def refresh_learning_feedback(
    db: AsyncSession,
    *,
    field_id: int,
    org_user: Any,
) -> dict[str, Any]:
    from backend.modules.vision.models.active_learning_service import (
        score_active_learning_observation,
    )

    payload = await collect_field_learning_inputs(
        db, field_id=field_id, org_user=org_user
    )
    enqueued: list[dict[str, Any]] = []
    for row in payload.get("rows") or []:
        if not row.get("enqueue_active_learning"):
            continue
        for observation_id in row.get("observation_ids") or []:
            scored = await score_active_learning_observation(
                db, observation_id=str(observation_id), user=org_user.user
            )
            if scored is None:
                continue
            candidate, created = scored
            enqueued.append(
                {
                    "observation_id": observation_id,
                    "candidate_id": candidate.id,
                    "created": created,
                    "signal": row["signal"],
                }
            )
    payload["feedback"] = {
        "auto_retrain": False,
        "never_activates_models": True,
        "active_learning_candidates": enqueued,
    }
    return payload
