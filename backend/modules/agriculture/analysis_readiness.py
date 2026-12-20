"""Capture and capability readiness for agriculture analysis runs."""

from __future__ import annotations

from typing import Any, Callable, Awaitable

from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.agriculture.capabilities import (
    CAPABILITIES,
    agriculture_capability_release_service,
    validate_capability_ids,
)
from backend.modules.agriculture.models import AgricultureFlight
from backend.modules.platform.identity.models import User
from backend.modules.vision.inference.contracts import video_analysis_port

ReadinessFn = Callable[..., Awaitable[dict[str, Any]]]


class AgricultureAnalysisReadinessError(ValueError):
    def __init__(self, readiness: dict[str, Any], unavailable: list[str]) -> None:
        super().__init__("One or more requested analyses are not ready")
        self.readiness = readiness
        self.unavailable = unavailable


async def compute_analysis_readiness(
    db: AsyncSession,
    *,
    flight: AgricultureFlight,
    user: User,
) -> dict[str, Any]:
    sources = await video_analysis_port.list_mission_sources(
        db,
        mission_id=flight.mission_id,
        org_id=flight.org_id,
        user_id=user.id,
    )
    releases = await agriculture_capability_release_service.active_release_snapshots(
        db,
        org_id=flight.org_id,
        user_id=user.id,
    )
    profile = dict(flight.profile_snapshot or {})
    sensors = set(profile.get("sensor_inventory") or ["rgb"])
    crop = str(profile.get("crop_type") or "").strip().lower()
    capture_finalized = flight.status in {
        "captured",
        "processing",
        "review",
        "failed",
    }
    capture_prerequisites = [
        {
            "id": "capture_finalized",
            "label": "Capture finalized",
            "satisfied": capture_finalized,
            "message": (
                "The flight recording is finalized."
                if capture_finalized
                else "Finish or finalize the flight before post-flight analysis."
            ),
        },
        {
            "id": "mission_video",
            "label": "Mission video available",
            "satisfied": bool(sources),
            "message": (
                f"{len(sources)} mission video source(s) are available."
                if sources
                else "Upload or finalize at least one mission video."
            ),
        },
        {
            "id": "rgb_capture",
            "label": "RGB sensor recorded",
            "satisfied": "rgb" in sensors,
            "message": (
                "RGB capture metadata is present."
                if "rgb" in sensors
                else "These post-flight analyses require RGB capture metadata."
            ),
        },
        {
            "id": "quality_target",
            "label": "Capture-quality target",
            "satisfied": profile.get("target_gsd_cm") is not None,
            "message": (
                f"Target ground sampling distance: {profile['target_gsd_cm']} cm."
                if profile.get("target_gsd_cm") is not None
                else (
                    "No target ground sampling distance was recorded; "
                    "quality will be reported with reduced context."
                )
            ),
        },
    ]
    capabilities: list[dict[str, Any]] = []
    for capability in CAPABILITIES.values():
        release = releases.get(capability.id)
        reasons: list[str] = []
        if not capture_finalized:
            reasons.append("Flight capture is not finalized.")
        if not sources:
            reasons.append("No mission video is available for analysis.")
        if capability.required_sensor not in sensors:
            reasons.append(f"Requires {capability.required_sensor.upper()} capture.")
        if capability.requires_model and release is None:
            reasons.append(
                "No production Vision model is released for this capability."
            )
        if release is not None and crop and release.get("crop_types"):
            supported = {str(item).strip().lower() for item in release["crop_types"]}
            if crop not in supported:
                reasons.append(
                    f"Released model is for {', '.join(sorted(supported))}, not {crop}."
                )
        conditions = dict(capability.capture_conditions or {})
        if capability.crop_specific and not crop:
            reasons.append(
                "A named crop is required for this crop-specific capability."
            )
        maximum_gsd = conditions.get("maximum_target_gsd_cm")
        if maximum_gsd is not None and (
            profile.get("target_gsd_cm") is None
            or float(profile["target_gsd_cm"]) > float(maximum_gsd)
        ):
            reasons.append(
                f"Requires target GSD at or below {maximum_gsd:g} cm/px."
            )
        allowed_orientations = set(
            conditions.get("allowed_camera_orientations") or []
        )
        if (
            allowed_orientations
            and profile.get("camera_orientation") not in allowed_orientations
        ):
            reasons.append(
                "Camera orientation is outside the released capture contract."
            )
        if conditions.get("camera_calibration_required") and not profile.get(
            "calibration_ids"
        ):
            reasons.append("A registered camera calibration is required.")
        if conditions.get("growth_stage_required") and not profile.get(
            "growth_stage"
        ):
            reasons.append(
                "Growth stage is required for this crop-specific classification."
            )
        available = not reasons
        capabilities.append(
            {
                "id": capability.id,
                "label": capability.label,
                "description": capability.description,
                "available": available,
                "recommended": available and capability.id in {"quality", "coverage"},
                "unavailable_reasons": reasons,
                "required_sensor": capability.required_sensor,
                "required_media": capability.required_media,
                "requires_model": capability.requires_model,
                "output_type": capability.output_type,
                "action_relevance": capability.action_relevance,
                "crop_specific": capability.crop_specific,
                "capture_conditions": conditions,
                "evaluation_thresholds": dict(capability.evaluation_thresholds or {}),
                "limitations": list(capability.limitations),
                "advanced_defaults": (
                    dict(release.get("inference_profile") or {})
                    if release is not None
                    else {}
                ),
                "release": release,
            }
        )
    return {
        "catalog_version": "agriculture-capabilities.v2",
        "flight_id": flight.id,
        "mission_id": flight.mission_id,
        "ready": any(item["available"] for item in capabilities),
        "media_count": len(sources),
        "sensor_inventory": sorted(sensors),
        "capture_prerequisites": capture_prerequisites,
        "capabilities": capabilities,
    }


async def resolve_analysis_request(
    db: AsyncSession,
    *,
    flight: AgricultureFlight,
    user: User,
    requested: list[object],
    readiness: ReadinessFn,
) -> tuple[list[str], dict[str, dict[str, Any]], dict[str, Any]]:
    capability_ids = validate_capability_ids(requested)
    if not capability_ids:
        capability_ids = ["quality", "coverage"]
    snapshot = await readiness(db, flight=flight, user=user)
    by_id = {item["id"]: item for item in snapshot["capabilities"]}
    unavailable = [
        capability_id
        for capability_id in capability_ids
        if not by_id[capability_id]["available"]
    ]
    if unavailable:
        raise AgricultureAnalysisReadinessError(snapshot, unavailable)
    releases = {
        capability_id: by_id[capability_id]["release"]
        for capability_id in capability_ids
        if by_id[capability_id]["release"] is not None
    }
    return capability_ids, releases, snapshot
