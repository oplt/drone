"""Crop/program solution packs that subset agriculture capabilities."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.modules.agriculture.capabilities import CAPABILITIES

PACK_VERSION = "solution_packs.v1"


@dataclass(frozen=True, slots=True)
class AgricultureSolutionPack:
    id: str
    label: str
    description: str
    capability_ids: tuple[str, ...]
    sensors: tuple[str, ...]
    capture_requirements: dict[str, Any]
    recommended_layers: tuple[str, ...]
    metrics: tuple[str, ...]
    action_templates: tuple[str, ...]
    limitations: tuple[str, ...]


SOLUTION_PACKS: dict[str, AgricultureSolutionPack] = {
    item.id: item
    for item in (
        AgricultureSolutionPack(
            id="corn_stand_establishment",
            label="Corn stand establishment",
            description="Emergence, gaps, and row structure for early corn.",
            capability_ids=("quality", "coverage", "stand_count", "row_detection"),
            sensors=("rgb",),
            capture_requirements={
                "maximum_target_gsd_cm": 2.0,
                "camera_orientation": "nadir",
                "growth_stage": "emergence to V6",
            },
            recommended_layers=("stand_gap", "plant_spacing", "coverage"),
            metrics=("stand_count", "gap_area_m2", "row_spacing_m"),
            action_templates=("replant_inspection", "gap_zone_export"),
            limitations=(
                "Requires explicit crop spacing in the field profile.",
                "Not a yield forecast.",
            ),
        ),
        AgricultureSolutionPack(
            id="orchard_fruit_counting",
            label="Orchard fruit counting",
            description="Visible fruit count and ripeness for one released crop.",
            capability_ids=("quality", "coverage", "fruit_counting", "ripeness_classification"),
            sensors=("rgb",),
            capture_requirements={
                "maximum_target_gsd_cm": 1.0,
                "camera_calibration_required": True,
                "allowed_camera_orientations": ["nadir", "oblique"],
            },
            recommended_layers=("fruit_count", "ripeness"),
            metrics=("visible_fruit_count", "ripeness_class_share"),
            action_templates=("harvest_inspection", "export_count_report"),
            limitations=(
                "Counts only visible fruit in the released crop-specific classes.",
                "Not a yield forecast.",
            ),
        ),
        AgricultureSolutionPack(
            id="vineyard_canopy_stress",
            label="Vineyard canopy/stress review",
            description="Canopy cover and RGB crop-health review for vines.",
            capability_ids=("quality", "coverage", "canopy_cover", "crop_health"),
            sensors=("rgb",),
            capture_requirements={"maximum_target_gsd_cm": 2.0, "camera_orientation": "nadir"},
            recommended_layers=("canopy_cover", "health"),
            metrics=("canopy_pct", "health_finding_count"),
            action_templates=("stress_inspection", "canopy_zone_export"),
            limitations=(
                "RGB health findings are not calibrated NDVI or a disease diagnosis.",
            ),
        ),
        AgricultureSolutionPack(
            id="weed_scouting",
            label="Weed scouting",
            description="Weed pressure and standing-water review for scout maps.",
            capability_ids=("quality", "coverage", "weed_detection", "standing_water"),
            sensors=("rgb",),
            capture_requirements={"maximum_target_gsd_cm": 2.0, "camera_orientation": "nadir"},
            recommended_layers=("weed_density", "temporalChanges"),
            metrics=("weed_area_m2", "hotspot_count", "standing_water_area_m2"),
            action_templates=("weed_intervention_zone", "scout_export"),
            limitations=("Detector classes must match the released Vision project.",),
        ),
    )
}


def get_pack(pack_id: str | None) -> AgricultureSolutionPack | None:
    if not pack_id:
        return None
    return SOLUTION_PACKS.get(str(pack_id).strip())


def pack_capability_ids(pack_id: str | None) -> frozenset[str] | None:
    pack = get_pack(pack_id)
    if pack is None:
        return None
    return frozenset(pack.capability_ids)


def pack_to_out(pack: AgricultureSolutionPack) -> dict[str, Any]:
    models = [
        {
            "capability_id": capability_id,
            "label": CAPABILITIES[capability_id].label,
            "requires_model": CAPABILITIES[capability_id].requires_model,
            "limitations": list(CAPABILITIES[capability_id].limitations),
        }
        for capability_id in pack.capability_ids
        if capability_id in CAPABILITIES
    ]
    return {
        "id": pack.id,
        "label": pack.label,
        "description": pack.description,
        "capability_ids": list(pack.capability_ids),
        "sensors": list(pack.sensors),
        "capture_requirements": dict(pack.capture_requirements),
        "models": models,
        "metrics": list(pack.metrics),
        "recommended_layers": list(pack.recommended_layers),
        "action_templates": list(pack.action_templates),
        "limitations": list(pack.limitations),
        "version": PACK_VERSION,
    }


def catalog_out() -> list[dict[str, Any]]:
    return [pack_to_out(pack) for pack in SOLUTION_PACKS.values()]


def assigned_pack_id(profile: Any | None) -> str | None:
    metadata = dict(
        getattr(profile, "metadata_json", None)
        or getattr(profile, "metadata", None)
        or {}
    )
    pack_id = metadata.get("solution_pack_id")
    return str(pack_id) if pack_id else None


def merge_pack_metadata(metadata: dict[str, Any] | None, pack_id: str | None) -> dict[str, Any]:
    merged = dict(metadata or {})
    if pack_id:
        merged["solution_pack_id"] = pack_id
    else:
        merged.pop("solution_pack_id", None)
    return merged
