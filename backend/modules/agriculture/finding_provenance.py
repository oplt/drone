"""Canonical per-finding provenance citation (finding_provenance.v1).

Assembled on read from observation, evidence, and inference-job records.
Does not require a schema migration.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping

PROVENANCE_CONTRACT_VERSION = "finding_provenance.v1"


def _value(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _isoformat(value: Any) -> Any:
    isoformat = getattr(value, "isoformat", None)
    return isoformat() if callable(isoformat) else value


def assemble_finding_provenance(
    *,
    observation: Any,
    evidence_assets: Iterable[Mapping[str, Any]] | None = None,
    canonical_rows: Iterable[Any] | None = None,
) -> dict[str, Any]:
    """Cite flight, media, time, geolocation, model, profile, and review."""
    stored = dict(_value(observation, "provenance", {}) or {})
    jobs = list(stored.get("inference_jobs") or [])
    first_job = jobs[0] if jobs else {}
    assets = list(evidence_assets or [])
    first_asset = assets[0] if assets else {}
    canonical = list(canonical_rows or [])
    first_canonical = canonical[0] if canonical else None

    media_id = first_asset.get("media_id") if first_asset else None
    if media_id is None:
        media_id = _value(first_canonical, "media_id")
    frame_index = first_asset.get("frame_index") if first_asset else None
    if frame_index is None:
        frame_index = _value(first_canonical, "frame_index")
    timestamp_seconds = (
        first_asset.get("timestamp_seconds") if first_asset else None
    )
    if timestamp_seconds is None:
        timestamp_seconds = _value(first_canonical, "timestamp_seconds")
    source_video_id = first_asset.get("source_video_id") if first_asset else None
    if source_video_id is None:
        source_video_id = first_job.get("source_video_id")
    if source_video_id is None:
        source_video_id = _value(first_canonical, "source_video_id")

    profile = first_job.get("inference_profile") or {}
    return {
        "version": PROVENANCE_CONTRACT_VERSION,
        "flight_id": _value(observation, "flight_id"),
        "run_id": stored.get("analysis_run_id") or _value(observation, "run_id"),
        "media_id": media_id,
        "source_video_id": source_video_id,
        "timestamp_seconds": timestamp_seconds,
        "frame_index": frame_index,
        "geolocation": {
            "georef_status": _value(observation, "georef_status"),
            "geometry": _value(observation, "geometry_geojson") or {},
        },
        "model_version": _value(observation, "model_version"),
        "model_checksum": first_job.get("model_hash")
        or first_job.get("model_checksum"),
        "inference_profile": profile,
        "aggregation_version": stored.get("aggregation_version"),
        "reviewer_decision": {
            "review_state": _value(observation, "review_state"),
            "review_label": _value(observation, "review_label"),
            "reviewed_at": _isoformat(_value(observation, "reviewed_at")),
        },
    }


def temporal_change_provenance(
    *, current: Any, previous: Any | None = None
) -> dict[str, Any]:
    """Embed current/reference citations on a temporal change payload."""
    return {
        "finding_provenance": assemble_finding_provenance(observation=current),
        "reference_finding_provenance": (
            assemble_finding_provenance(observation=previous)
            if previous is not None
            else None
        ),
    }
