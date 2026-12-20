"""Assemble field evolution series, gaps, and intervention outcome comparison."""

from __future__ import annotations

from itertools import pairwise
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.agriculture.fields.field_evolution import (
    EVOLUTION_VERSION,
    FAMILIES,
    FAMILY_LABELS,
    _attr,
    classify_family,
    crop_context,
    delta_pct,
    derive_state,
    evaluate_pair,
    evolution_gap,
    family_narrative,
    family_snapshot,
    flight_eligible,
    overlapping_area_m2,
)
from backend.modules.agriculture.interventions.intervention_models import (
    AgricultureInterventionZone,
)
from backend.modules.agriculture.models import (
    AgricultureAnalysisLayer,
    AgricultureAnalysisRun,
    AgricultureObservation,
)
from backend.modules.agriculture.repository import agriculture_repository
from backend.modules.agriculture.temporal.comparability import DEFAULT_MIN_COMPARABILITY
from backend.modules.agriculture.temporal.models import AgricultureFlightAlignment


def build_family(
    family: str,
    *,
    flights: list[Any],
    runs: dict[str, Any],
    observations: dict[str, list[Any]],
    last_completed_pair: dict[str, Any] | None,
) -> dict[str, Any]:
    series: list[dict[str, Any]] = []
    seen_types: set[str] = set()
    for flight in flights:
        area, count, types = family_snapshot(observations.get(flight.id, []), family)
        seen_types.update(types)
        run = runs.get(flight.id)
        series.append(
            {
                "flight_id": flight.id,
                "created_at": getattr(flight, "created_at", None),
                "area_m2": area,
                "count": count,
                "run_id": getattr(run, "id", None) if run is not None else None,
                "model_versions": dict(getattr(run, "model_versions", None) or {})
                if run is not None
                else {},
            }
        )
    previous_area = 0.0
    current_area = series[-1]["area_m2"] if series else 0.0
    family_changes: list[Any] = []
    last_status = None
    confidence = 0.0
    if last_completed_pair is not None:
        last_status = last_completed_pair["status"]
        previous_area = next(
            (
                point["area_m2"]
                for point in series
                if point["flight_id"] == last_completed_pair["reference_flight_id"]
            ),
            0.0,
        )
        current_area = next(
            (
                point["area_m2"]
                for point in series
                if point["flight_id"] == last_completed_pair["current_flight_id"]
            ),
            current_area,
        )
        family_changes = [
            row
            for row in last_completed_pair.get("changes") or []
            if classify_family(_attr(row, "observation_type")) == family
        ]
        scores = [float(_attr(row, "confidence") or 0.0) for row in family_changes]
        comparability_score = float(
            (last_completed_pair.get("comparability") or {}).get("score") or 0.0
        )
        confidence = min(scores) * comparability_score if scores else comparability_score * 0.5
    pct = delta_pct(previous_area, current_area)
    state = (
        derive_state(previous_area=previous_area, current_area=current_area, changes=family_changes)
        if last_completed_pair and last_completed_pair["status"] == "completed"
        else "insufficient_data"
    )
    return {
        "family": family,
        "label": FAMILY_LABELS[family],
        "state": state,
        "narrative": family_narrative(family, state, delta_pct=pct, current_area=current_area),
        "series": series,
        "net_area_delta_m2": float(current_area - previous_area),
        "net_area_delta_pct": pct,
        "last_pair_status": last_status,
        "confidence": float(max(0.0, min(1.0, confidence))),
        "observation_types": sorted(seen_types),
        "uncertainty": {
            "requires_comparable_pair": last_completed_pair is None or last_status != "completed",
            "comparability_score": (last_completed_pair or {})
            .get("comparability", {})
            .get("score"),
            "excluded_rejected": True,
            "not_agronomic_diagnosis": True,
        },
        "provenance": {
            "flight_ids": [flight.id for flight in flights],
            "source_runs": last_completed_pair.get("source_runs") if last_completed_pair else {},
            "comparison_id": last_completed_pair.get("comparison_id")
            if last_completed_pair
            else None,
            "model_versions": series[-1]["model_versions"] if series else {},
        },
    }


def score_intervention(
    zone: Any,
    *,
    flights: list[Any],
    runs: dict[str, Any],
    observations: dict[str, list[Any]],
    pair_lookup: dict[tuple[str, str], dict[str, Any]],
    evaluate,
) -> dict[str, Any]:
    family = classify_family(getattr(zone, "category", None))
    source_id = zone.flight_id
    reviewed_at = getattr(zone, "reviewed_at", None) or getattr(zone, "created_at", None)
    follow_ups = [
        flight
        for flight in flights
        if flight.id != source_id
        and getattr(flight, "created_at", None)
        and reviewed_at
        and flight.created_at > reviewed_at
    ]
    before_area = overlapping_area_m2(
        zone.geometry_geojson, observations.get(source_id, []), family
    )
    base = {
        "zone_id": zone.id,
        "name": zone.name,
        "category": zone.category,
        "family": family,
        "approved_at": reviewed_at,
        "source_flight_id": source_id,
        "before_area_m2": before_area,
    }
    if not follow_ups:
        return {
            **base,
            "follow_up_flight_id": None,
            "after_area_m2": None,
            "delta_area_m2": None,
            "outcome": "insufficient_followup",
            "confidence": 0.0,
            "uncertainty": {"reason": "no_comparable_follow_up_flight"},
            "provenance": {"before_run_id": getattr(runs.get(source_id), "id", None)},
        }
    follow = follow_ups[-1]
    source = next((flight for flight in flights if flight.id == source_id), None)
    if source is None:
        pair = {
            "status": "incompatible",
            "blockers": ["source_flight_not_comparable"],
            "comparability": {},
            "source_runs": {},
            "comparison_id": None,
        }
    else:
        pair = pair_lookup.get((follow.id, source_id)) or evaluate(current=follow, reference=source)
    after_area = overlapping_area_m2(zone.geometry_geojson, observations.get(follow.id, []), family)
    provenance = {
        "before_run_id": (pair.get("source_runs") or {}).get("reference"),
        "after_run_id": (pair.get("source_runs") or {}).get("current"),
        "comparison_id": pair.get("comparison_id"),
        "source_observation_ids": list(getattr(zone, "source_observation_ids", None) or []),
    }
    if pair["status"] != "completed":
        return {
            **base,
            "follow_up_flight_id": follow.id,
            "after_area_m2": after_area,
            "delta_area_m2": None,
            "outcome": "incomparable",
            "confidence": float((pair.get("comparability") or {}).get("score") or 0.0),
            "uncertainty": {
                "reason": "follow_up_not_comparable",
                "blockers": pair.get("blockers") or [],
                "status": pair["status"],
            },
            "provenance": provenance,
        }
    if before_area <= 0 and after_area <= 0:
        outcome = "unchanged"
    elif before_area <= 0 and after_area > 0:
        outcome = "worsened"
    elif after_area <= before_area * 0.8:
        outcome = "improved"
    elif after_area >= before_area * 1.2:
        outcome = "worsened"
    else:
        outcome = "unchanged"
    return {
        **base,
        "follow_up_flight_id": follow.id,
        "after_area_m2": after_area,
        "delta_area_m2": after_area - before_area,
        "outcome": outcome,
        "confidence": float((pair.get("comparability") or {}).get("score") or 0.0),
        "uncertainty": {
            "method": "zone_geometry_intersection_with_family_observations",
            "not_causal_proof": True,
            "comparability_score": (pair.get("comparability") or {}).get("score"),
        },
        "provenance": provenance,
    }


def build_evolution(
    *,
    field_id: int,
    profile: Any | None,
    flights: list[Any],
    runs: dict[str, Any],
    layers: dict[str, Any],
    observations: dict[str, list[Any]],
    zones: list[Any],
    alignments: dict[tuple[str, str], Any],
    min_quality_score: float = 0.6,
) -> dict[str, Any]:
    eligible = [
        flight for flight in flights if flight_eligible(flight, min_quality_score=min_quality_score)
    ]
    eligible.sort(key=lambda item: (item.created_at, item.id))

    def _evaluate(*, current: Any, reference: Any) -> dict[str, Any]:
        return evaluate_pair(
            current=current,
            reference=reference,
            current_run=runs.get(current.id),
            reference_run=runs.get(reference.id),
            current_layer=layers.get(current.id),
            reference_layer=layers.get(reference.id),
            current_observations=observations.get(current.id, []),
            reference_observations=observations.get(reference.id, []),
            alignment_row=alignments.get((current.id, reference.id)),
            min_quality_score=min_quality_score,
        )

    consecutive: list[dict[str, Any]] = []
    gaps: list[dict[str, Any]] = []
    pair_lookup: dict[tuple[str, str], dict[str, Any]] = {}
    for reference, current in pairwise(eligible):
        pair = _evaluate(current=current, reference=reference)
        pair_lookup[(current.id, reference.id)] = pair
        if pair["status"] == "completed":
            consecutive.append(pair)
        else:
            gaps.append(evolution_gap(pair))
    last_completed = consecutive[-1] if consecutive else None
    context = crop_context(profile)
    return {
        "field_id": field_id,
        "methodology_version": EVOLUTION_VERSION,
        "crop_context": context,
        "comparable_flight_count": len(eligible),
        "families": [
            build_family(
                family,
                flights=eligible,
                runs=runs,
                observations=observations,
                last_completed_pair=last_completed,
            )
            for family in FAMILIES
        ],
        "intervention_outcomes": [
            score_intervention(
                zone,
                flights=eligible,
                runs=runs,
                observations=observations,
                pair_lookup=pair_lookup,
                evaluate=_evaluate,
            )
            for zone in zones
        ],
        "gaps": gaps,
        "provenance": {
            "flight_ids": [flight.id for flight in eligible],
            "completed_comparison_ids": [
                pair.get("comparison_id") for pair in consecutive if pair.get("comparison_id")
            ],
            "methodology": {
                "evolution": EVOLUTION_VERSION,
                "comparison": "observation_change.v1",
                "comparability": "flight_comparability_v1",
                "matching": "same_type_geometric_overlap",
            },
        },
        "uncertainty": {
            "min_comparability": DEFAULT_MIN_COMPARABILITY,
            "incompatible_pairs_excluded": True,
            "not_agronomic_diagnosis": True,
            "crop_context_complete": bool(context.get("complete")),
            "gap_count": len(gaps),
        },
    }


class AgricultureFieldEvolutionService:
    async def for_field(
        self,
        db: AsyncSession,
        *,
        field_id: int,
        user: Any,
        min_quality_score: float = 0.6,
    ) -> dict[str, Any]:
        profile = await agriculture_repository.get_profile(db, field_id=field_id, user=user)
        flights = await agriculture_repository.list_flights(
            db, field_id=field_id, user=user, limit=100
        )
        runs: dict[str, AgricultureAnalysisRun] = {}
        layers: dict[str, AgricultureAnalysisLayer] = {}
        observations: dict[str, list[AgricultureObservation]] = {}
        for flight in flights:
            run = await db.scalar(
                select(AgricultureAnalysisRun)
                .where(
                    AgricultureAnalysisRun.flight_id == flight.id,
                    AgricultureAnalysisRun.status.in_(["review", "completed", "published"]),
                )
                .order_by(AgricultureAnalysisRun.created_at.desc())
                .limit(1)
            )
            if run is None:
                continue
            runs[flight.id] = run
            layer = await db.scalar(
                select(AgricultureAnalysisLayer).where(
                    AgricultureAnalysisLayer.run_id == run.id,
                    AgricultureAnalysisLayer.layer_name == "quality",
                )
            )
            if layer is not None:
                layers[flight.id] = layer
            observations[flight.id] = list(
                (
                    await db.scalars(
                        select(AgricultureObservation).where(
                            AgricultureObservation.run_id == run.id
                        )
                    )
                ).all()
            )
        zones = [
            zone
            for zone in (
                await db.scalars(
                    select(AgricultureInterventionZone)
                    .where(
                        AgricultureInterventionZone.field_id == field_id,
                        AgricultureInterventionZone.status == "approved",
                    )
                    .order_by(AgricultureInterventionZone.reviewed_at.asc())
                )
            ).all()
            if zone.flight_id in {flight.id for flight in flights}
        ]
        alignments = {
            (row.current_flight_id, row.reference_flight_id): row
            for row in (
                await db.scalars(
                    select(AgricultureFlightAlignment).where(
                        AgricultureFlightAlignment.field_id == field_id
                    )
                )
            ).all()
        }
        return build_evolution(
            field_id=field_id,
            profile=profile,
            flights=flights,
            runs=runs,
            layers=layers,
            observations=observations,
            zones=zones,
            alignments=alignments,
            min_quality_score=min_quality_score,
        )


agriculture_field_evolution_service = AgricultureFieldEvolutionService()
