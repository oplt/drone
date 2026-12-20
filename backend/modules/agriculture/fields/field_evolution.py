"""Multi-flight geospatial-temporal crop intelligence from comparable captures."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from shapely.geometry import GeometryCollection, shape

from backend.modules.agriculture.temporal.analysis import (
    alignment_metrics,
    build_changes,
    summarize_changes,
)
from backend.modules.agriculture.temporal.comparability import score_comparability

EVOLUTION_VERSION = "field_evolution.v1"
ELIGIBLE_FLIGHT_STATUSES = {"review", "published", "archived", "captured"}
FAMILIES = ("weed_pressure", "stand_gap", "anomaly")
FAMILY_LABELS = {
    "weed_pressure": "Weed pressure",
    "stand_gap": "Stand gaps",
    "anomaly": "Anomaly zones",
}
FAMILY_TOKENS = {
    "weed_pressure": ("weed",),
    "stand_gap": ("stand_gap", "emergence_issue", "missing_plant"),
    "anomaly": (
        "abnormal_crop_health",
        "agriculture_anomaly",
        "crop_stress",
        "standing_water",
        "anomaly",
        "stress",
    ),
}


def classify_family(observation_type: str | None) -> str | None:
    normalized = str(observation_type or "").lower().replace("-", "_").replace(" ", "_")
    if not normalized:
        return None
    for family, tokens in FAMILY_TOKENS.items():
        if any(token in normalized for token in tokens):
            return family
    return None


def _geometry(value: dict[str, Any] | None):
    if not value:
        return GeometryCollection()
    try:
        candidate = value.get("geometry") if value.get("type") == "Feature" else value
        return shape(candidate) if candidate else GeometryCollection()
    except (TypeError, ValueError):
        return GeometryCollection()


def _attr(row: Any, key: str, default: Any = None) -> Any:
    if isinstance(row, dict):
        return row.get(key, default)
    return getattr(row, key, default)


def _usable(observations: Iterable[Any]) -> list[Any]:
    return [
        row
        for row in observations
        if _attr(row, "review_state") != "rejected" and not _attr(row, "merged_into_id")
    ]


def overlapping_area_m2(
    zone_geometry: dict[str, Any] | None, observations: Iterable[Any], family: str | None
) -> float:
    zone = _geometry(zone_geometry)
    if zone.is_empty:
        return 0.0
    total = 0.0
    for row in _usable(observations):
        if family and classify_family(_attr(row, "observation_type")) != family:
            continue
        geom = _geometry(_attr(row, "geometry_geojson") or {})
        if geom.is_empty or geom.area <= 0:
            if not geom.is_empty and zone.contains(geom.centroid):
                total += float(_attr(row, "area_m2") or 0.0)
            continue
        intersection = geom.intersection(zone)
        if intersection.is_empty:
            continue
        total += float(_attr(row, "area_m2") or 0.0) * float(intersection.area / geom.area)
    return float(total)


def family_snapshot(observations: Iterable[Any], family: str) -> tuple[float, int, list[str]]:
    rows = [
        row
        for row in _usable(observations)
        if classify_family(_attr(row, "observation_type")) == family
    ]
    types = sorted({str(_attr(row, "observation_type")) for row in rows})
    return float(sum(float(_attr(row, "area_m2") or 0.0) for row in rows)), len(rows), types


def derive_state(*, previous_area: float, current_area: float, changes: Iterable[Any]) -> str:
    rows = list(changes)
    if previous_area <= 0 and current_area > 0:
        return "newly_appearing"
    if previous_area > 0 and current_area <= 0:
        return "resolving"
    if previous_area <= 0 and current_area <= 0:
        return "insufficient_data"
    ratio = (current_area - previous_area) / previous_area
    if ratio > 0.2:
        return "expanding"
    if ratio < -0.2:
        return "shrinking"
    states = [_attr(row, "state") for row in rows]
    if states and all(state == "resolved" for state in states):
        return "resolving"
    return "persisting"


def family_narrative(
    family: str, state: str, *, delta_pct: float | None, current_area: float
) -> str:
    label = FAMILY_LABELS[family]
    pct = abs(float(delta_pct)) if delta_pct is not None else None
    if state == "expanding" and pct is not None:
        return f"{label} expanded {pct:.0f}% since previous comparable flight."
    if state == "shrinking" and pct is not None:
        return f"{label} contracted {pct:.0f}% since previous comparable flight."
    if state == "newly_appearing":
        return f"{label} newly appeared on the latest comparable flight ({current_area:.1f} m²)."
    if state == "resolving":
        return f"{label} resolved or fell below detection on the latest comparable flight."
    if state == "persisting":
        return f"{label} persist across comparable flights ({current_area:.1f} m² remaining)."
    return f"{label} needs another comparable flight before change can be stated."


def delta_pct(previous_area: float, current_area: float) -> float | None:
    if previous_area <= 0:
        return None
    return float(((current_area - previous_area) / previous_area) * 100.0)


def crop_context(profile: Any | None) -> dict[str, Any]:
    if profile is None:
        return {"complete": False, "reasons": ["field_profile_missing"]}
    crop_type = getattr(profile, "crop_type", None)
    return {
        "crop_type": crop_type,
        "variety": getattr(profile, "variety", None),
        "season": getattr(profile, "season", None),
        "growth_stage": getattr(profile, "growth_stage", None),
        "expected_plant_spacing_m": getattr(profile, "expected_plant_spacing_m", None),
        "stand_gap_multiplier": getattr(profile, "stand_gap_multiplier", None),
        "complete": bool(crop_type),
        "reasons": [] if crop_type else ["crop_type_unspecified"],
    }


def flight_eligible(flight: Any, *, min_quality_score: float) -> bool:
    if getattr(flight, "status", None) not in ELIGIBLE_FLIGHT_STATUSES:
        return False
    quality = dict(getattr(flight, "quality_summary", None) or {})
    if quality.get("status") not in {"pass", "warning"}:
        return False
    return float(quality.get("score") or 0.0) >= min_quality_score


def evolution_gap(pair: dict[str, Any]) -> dict[str, Any]:
    status = str(pair.get("status") or "pending")
    return {
        "current_flight_id": pair["current_flight_id"],
        "reference_flight_id": pair["reference_flight_id"],
        "status": status,
        "blockers": pair.get("blockers") or [],
        "warnings": pair.get("warnings") or [],
        "reason": "incompatible_capture_or_model_contract" if status == "incompatible" else status,
    }


def evaluate_pair(
    *,
    current: Any,
    reference: Any,
    current_run: Any | None,
    reference_run: Any | None,
    current_layer: Any | None,
    reference_layer: Any | None,
    current_observations: Iterable[Any],
    reference_observations: Iterable[Any],
    alignment_row: Any | None,
    min_quality_score: float,
) -> dict[str, Any]:
    if current_run is None or reference_run is None:
        return {
            "status": "pending",
            "current_flight_id": current.id,
            "reference_flight_id": reference.id,
            "comparison_id": getattr(alignment_row, "id", None),
            "comparability": {},
            "alignment": {},
            "source_runs": {},
            "changes": [],
            "summary": {},
            "blockers": ["missing_completed_analysis_run"],
            "warnings": [],
        }
    alignment = alignment_metrics(current_layer, reference_layer)
    comparability = score_comparability(
        current=current,
        reference=reference,
        current_run=current_run,
        reference_run=reference_run,
        alignment=alignment,
        min_quality_score=min_quality_score,
    )
    blockers = list(comparability.get("blockers") or [])
    status = (
        "failed"
        if alignment.get("status") == "failed"
        else "incompatible"
        if not comparability.get("eligible")
        else "completed"
    )
    changes: list[dict[str, Any]] = []
    if status == "completed":
        changes = build_changes(
            current_observations,
            reference_observations,
            current_flight_id=current.id,
            reference_flight_id=reference.id,
            field_id=current.field_id,
        )
        for payload in changes:
            uncertainty = dict(payload.get("uncertainty") or {})
            uncertainty["comparability_warnings"] = list(comparability.get("warnings") or [])
            uncertainty["comparability_score"] = comparability.get("score")
            payload["uncertainty"] = uncertainty
    return {
        "status": status,
        "current_flight_id": current.id,
        "reference_flight_id": reference.id,
        "comparison_id": getattr(alignment_row, "id", None),
        "comparability": comparability,
        "alignment": alignment,
        "source_runs": {"current": current_run.id, "reference": reference_run.id},
        "changes": changes,
        "summary": summarize_changes(changes) if changes else {},
        "blockers": blockers,
        "warnings": list(comparability.get("warnings") or []),
    }
