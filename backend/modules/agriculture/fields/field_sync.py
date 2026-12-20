"""Apply queued field review/actions and surface explicit sync conflicts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.agriculture.events import emit_agriculture_event
from backend.modules.agriculture.fields.service import field_service
from backend.modules.agriculture.interventions.intervention_models import (
    AgricultureInterventionZone,
)
from backend.modules.agriculture.interventions.intervention_service import (
    InterventionZoneConflict,
    agriculture_intervention_zone_service,
)
from backend.modules.agriculture.repository import agriculture_repository
from backend.modules.agriculture.temporal.models import AgricultureReviewAudit
from backend.modules.governance.policy import Capability, decide_capability
from backend.observability.audit import emit_audit_event

REVIEW_STATUSES = frozenset({"confirmed", "rejected", "relabelled"})
TERMINAL_REVIEW = frozenset({"confirmed", "rejected", "relabelled"})


def conflict_payload(
    *,
    op_id: str,
    kind: str,
    target_id: str,
    reason: str,
    server_state: dict[str, Any],
    client_expected: dict[str, Any],
) -> dict[str, Any]:
    return {
        "op_id": op_id,
        "kind": kind,
        "target_id": target_id,
        "reason": reason,
        "server_state": server_state,
        "client_expected": client_expected,
    }


async def _apply_observation_review(
    db: AsyncSession,
    *,
    op: dict[str, Any],
    user: Any,
) -> dict[str, Any] | None:
    observation = await agriculture_repository.get_observation(
        db, observation_id=op["target_id"], user=user
    )
    if observation is None:
        return conflict_payload(
            op_id=op["id"],
            kind=op["kind"],
            target_id=op["target_id"],
            reason="observation_not_found",
            server_state={},
            client_expected={"review_state": op.get("expected_review_state")},
        )
    payload = dict(op.get("payload") or {})
    requested = str(payload.get("status") or "")
    if requested not in REVIEW_STATUSES:
        return conflict_payload(
            op_id=op["id"],
            kind=op["kind"],
            target_id=observation.id,
            reason="invalid_review_status",
            server_state={"review_state": observation.review_state},
            client_expected={"status": requested},
        )
    expected = op.get("expected_review_state")
    if expected is not None and observation.review_state != expected:
        if observation.review_state == requested:
            return None
        return conflict_payload(
            op_id=op["id"],
            kind=op["kind"],
            target_id=observation.id,
            reason="review_state_conflict",
            server_state={"review_state": observation.review_state},
            client_expected={"review_state": expected, "status": requested},
        )
    previous = observation.review_state
    observation.review_state = requested
    observation.review_label = payload.get("label")
    observation.review_note = payload.get("note")
    observation.reviewed_at = datetime.now(UTC)
    db.add(
        AgricultureReviewAudit(
            observation_id=observation.id,
            actor_user_id=getattr(user, "id", None),
            org_id=getattr(user, "org_id", None),
            action="review",
            from_state=previous,
            to_state=requested,
            reason=payload.get("note"),
            payload={"label": payload.get("label"), "sync": True},
        )
    )
    emit_agriculture_event(
        "observation_reviewed",
        flight_id=observation.flight_id,
        observation_id=observation.id,
        review_state=requested,
    )
    emit_audit_event(
        event_name="agriculture_observation_reviewed",
        action="sync_review",
        resource_type="agriculture_observation",
        result="success",
        actor_type="user",
        actor_id=str(getattr(user, "id", "")),
        resource_id=observation.id,
        extra={"from_state": previous, "to_state": requested},
    )
    return None


async def _apply_zone_op(
    db: AsyncSession,
    *,
    op: dict[str, Any],
    user: Any,
) -> dict[str, Any] | None:
    zone = await db.get(AgricultureInterventionZone, op["target_id"])
    if zone is None:
        return conflict_payload(
            op_id=op["id"],
            kind=op["kind"],
            target_id=op["target_id"],
            reason="zone_not_found",
            server_state={},
            client_expected={"revision": op.get("expected_revision")},
        )
    field = await field_service.get_owned(db, user=user, field_id=zone.field_id)
    if field is None:
        return conflict_payload(
            op_id=op["id"],
            kind=op["kind"],
            target_id=zone.id,
            reason="zone_not_found",
            server_state={},
            client_expected={"revision": op.get("expected_revision")},
        )
    payload = dict(op.get("payload") or {})
    expected = int(op.get("expected_revision") or payload.get("expected_revision") or 0)
    if op["kind"] == "zone_approval":
        decision = decide_capability(user.role, Capability.INTERVENTION_APPROVE)
        if not decision.allowed:
            return conflict_payload(
                op_id=op["id"],
                kind=op["kind"],
                target_id=zone.id,
                reason="capability_denied",
                server_state={"status": zone.status, "revision": zone.revision},
                client_expected={"revision": expected},
            )
    try:
        if op["kind"] == "zone_approval":
            await agriculture_intervention_zone_service.review(
                db,
                zone=zone,
                status=str(payload.get("status")),
                note=str(payload.get("note") or "offline sync"),
                expected_revision=expected,
                user_id=getattr(user, "id", None),
            )
            return None
        values = {
            "expected_revision": expected,
            **{
                key: payload[key]
                for key in ("name", "category", "geometry_geojson")
                if key in payload
            },
        }
        await agriculture_intervention_zone_service.update(
            db,
            zone=zone,
            field=field,
            values=values,
            user_id=getattr(user, "id", None),
        )
        return None
    except InterventionZoneConflict as exc:
        return conflict_payload(
            op_id=op["id"],
            kind=op["kind"],
            target_id=zone.id,
            reason=str(exc),
            server_state={"status": zone.status, "revision": zone.revision},
            client_expected={"revision": expected},
        )
    except ValueError as exc:
        return conflict_payload(
            op_id=op["id"],
            kind=op["kind"],
            target_id=zone.id,
            reason=str(exc),
            server_state={"status": zone.status, "revision": zone.revision},
            client_expected={"revision": expected},
        )


async def apply_sync_ops(
    db: AsyncSession,
    *,
    user: Any,
    ops: list[dict[str, Any]],
) -> dict[str, Any]:
    applied: list[str] = []
    conflicts: list[dict[str, Any]] = []
    ignored: list[str] = []
    for op in ops:
        kind = str(op.get("kind") or "")
        if kind == "observation_review":
            conflict = await _apply_observation_review(db, op=op, user=user)
        elif kind in {"zone_approval", "zone_update"}:
            conflict = await _apply_zone_op(db, op=op, user=user)
        else:
            ignored.append(str(op.get("id") or ""))
            continue
        if conflict is None:
            applied.append(str(op["id"]))
        else:
            conflicts.append(conflict)
    return {"applied": applied, "conflicts": conflicts, "ignored": ignored}
