"""Deterministic field-flight alignment and observation change detection."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from typing import Any

from shapely.geometry import GeometryCollection, shape
from shapely.ops import unary_union

from backend.modules.agriculture.finding_provenance import temporal_change_provenance
from backend.modules.agriculture.models import (
    AgricultureAnalysisLayer,
    AgricultureObservation,
)


def stable_temporal_id(*parts: object) -> str:
    return hashlib.sha256("|".join(str(part) for part in parts).encode()).hexdigest()[:32]


def _geometry(value: dict[str, Any] | None):
    if not value:
        return GeometryCollection()
    try:
        candidate = value.get("geometry") if value.get("type") == "Feature" else value
        return shape(candidate) if candidate else GeometryCollection()
    except (TypeError, ValueError):
        return GeometryCollection()


def _layer_union(layer: AgricultureAnalysisLayer | None):
    if layer is None:
        return GeometryCollection()
    geometries = [
        _geometry(feature.get("geometry")) for feature in (layer.geojson or {}).get("features", [])
    ]
    return (
        unary_union([geometry for geometry in geometries if not geometry.is_empty])
        if geometries
        else GeometryCollection()
    )


def alignment_metrics(
    current_layer: AgricultureAnalysisLayer | None, reference_layer: AgricultureAnalysisLayer | None
) -> dict[str, Any]:
    current = _layer_union(current_layer)
    reference = _layer_union(reference_layer)
    if current.is_empty or reference.is_empty:
        return {
            "status": "failed",
            "method": "quality_footprints",
            "alignment_score": 0.0,
            "overlap_pct": 0.0,
            "failure_reasons": ["missing_quality_footprints"],
            "transform": {},
        }
    intersection = current.intersection(reference).area
    union = current.union(reference).area
    overlap = intersection / union if union else 0.0
    return {
        "status": "aligned" if overlap >= 0.35 else "low_confidence",
        "method": "quality_footprints_identity_transform",
        "alignment_score": float(overlap),
        "overlap_pct": float(overlap * 100),
        "failure_reasons": [] if overlap >= 0.35 else ["insufficient_spatial_overlap"],
        "transform": {"type": "identity", "crs": "EPSG:4326"},
        "metrics": {
            "current_area_m2_approx": float(current.area),
            "reference_area_m2_approx": float(reference.area),
        },
    }


def _comparison_state(
    current: AgricultureObservation,
    previous: AgricultureObservation | None,
    intersection_ratio: float,
) -> tuple[str, float | None, float | None, float]:
    if previous is None:
        return "new", current.area_m2, current.area_m2, float(current.confidence * 0.8)
    delta_area = (
        (current.area_m2 - previous.area_m2)
        if current.area_m2 is not None and previous.area_m2 is not None
        else None
    )
    delta_intensity = float(current.severity - previous.severity)
    area_ratio = (delta_area / max(abs(previous.area_m2), 1.0)) if delta_area is not None else 0.0
    if intersection_ratio < 0.05:
        return (
            "new",
            current.area_m2,
            delta_area,
            float(min(current.confidence, previous.confidence) * 0.75),
        )
    if area_ratio > 0.2 or delta_intensity > 0.15:
        state = "expanding"
    elif area_ratio < -0.2 or delta_intensity < -0.15:
        state = "improving"
    else:
        state = "stable"
    return (
        state,
        current.area_m2,
        delta_area,
        float(min(current.confidence, previous.confidence) * max(0.0, intersection_ratio)),
    )


def build_changes(
    current: Iterable[AgricultureObservation],
    previous: Iterable[AgricultureObservation],
    *,
    current_flight_id: str,
    reference_flight_id: str,
    field_id: int,
) -> list[dict[str, Any]]:
    current_rows = [
        row
        for row in current
        if row.review_state != "rejected" and not getattr(row, "merged_into_id", None)
    ]
    previous_rows = [
        row
        for row in previous
        if row.review_state != "rejected" and not getattr(row, "merged_into_id", None)
    ]
    matched_previous: set[str] = set()
    output: list[dict[str, Any]] = []
    for row in sorted(current_rows, key=lambda item: (item.observation_type, item.id)):
        current_geometry = _geometry(row.geometry_geojson)
        candidates = [
            candidate
            for candidate in previous_rows
            if candidate.id not in matched_previous
            and candidate.observation_type == row.observation_type
        ]
        best: tuple[float, AgricultureObservation | None] = (0.0, None)
        for candidate in candidates:
            previous_geometry = _geometry(candidate.geometry_geojson)
            if current_geometry.is_empty or previous_geometry.is_empty:
                ratio = 0.0
            else:
                union_area = current_geometry.union(previous_geometry).area
                ratio = (
                    current_geometry.intersection(previous_geometry).area / union_area
                    if union_area
                    else 0.0
                )
            if ratio > best[0]:
                best = (ratio, candidate)
        matched = best[1] if best[0] >= 0.05 else None
        state, area, delta_area, confidence = _comparison_state(row, matched, best[0])
        if matched is not None:
            matched_previous.add(matched.id)
        evidence = [*row.evidence_ids, *(matched.evidence_ids if matched else [])]
        output.append(
            {
                "id": stable_temporal_id(
                    current_flight_id, reference_flight_id, row.id, matched.id if matched else "new"
                ),
                "field_id": field_id,
                "current_flight_id": current_flight_id,
                "reference_flight_id": reference_flight_id,
                "current_observation_id": row.id,
                "previous_observation_id": matched.id if matched else None,
                "observation_type": row.observation_type,
                "state": state,
                "geometry_geojson": row.geometry_geojson,
                "reference_geometry_geojson": matched.geometry_geojson if matched else {},
                "area_m2": area,
                "delta_area_m2": delta_area,
                "delta_intensity": float(row.severity - matched.severity) if matched else None,
                "confidence": confidence,
                "evidence_ids": evidence,
                "uncertainty": {
                    "intersection_ratio": best[0],
                    "excluded_rejected": True,
                    "comparison_policy": "same_type_geometric_overlap",
                    "minimum_match_overlap": 0.05,
                    **temporal_change_provenance(current=row, previous=matched),
                },
            }
        )
    for row in previous_rows:
        if row.id in matched_previous:
            continue
        output.append(
            {
                "id": stable_temporal_id(
                    current_flight_id, reference_flight_id, "resolved", row.id
                ),
                "field_id": field_id,
                "current_flight_id": current_flight_id,
                "reference_flight_id": reference_flight_id,
                "current_observation_id": None,
                "previous_observation_id": row.id,
                "observation_type": row.observation_type,
                "state": "resolved",
                "geometry_geojson": {},
                "reference_geometry_geojson": row.geometry_geojson,
                "area_m2": None,
                "delta_area_m2": -(row.area_m2 or 0.0),
                "delta_intensity": -row.severity,
                "confidence": float(row.confidence * 0.7),
                "evidence_ids": list(row.evidence_ids),
                "uncertainty": {
                    "intersection_ratio": 0.0,
                    "excluded_rejected": True,
                    "comparison_policy": "unmatched_previous_observation",
                    **temporal_change_provenance(current=row),
                },
            }
        )
    return output


def summarize_changes(changes: Iterable[Any]) -> dict[str, float | int]:
    rows = list(changes)

    def value(row: Any, key: str, default: Any = None) -> Any:
        return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)

    summary: dict[str, float | int] = {
        state: sum(value(row, "state") == state for row in rows)
        for state in ("new", "expanding", "stable", "improving", "resolved")
    }
    summary["persistent"] = sum(
        value(row, "state") in {"expanding", "stable", "improving"} for row in rows
    )
    summary["count_change"] = int(summary["new"]) - int(summary["resolved"])
    summary["area_change_m2"] = float(
        sum(float(value(row, "delta_area_m2", 0) or 0) for row in rows)
    )
    summary["current_area_m2"] = float(sum(float(value(row, "area_m2", 0) or 0) for row in rows))
    summary["reference_area_m2"] = max(
        0.0, float(summary["current_area_m2"]) - float(summary["area_change_m2"])
    )
    return summary
