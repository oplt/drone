"""Canonical finding provenance citation contract."""

from datetime import UTC, datetime
from types import SimpleNamespace

from backend.modules.agriculture.finding_provenance import (
    PROVENANCE_CONTRACT_VERSION,
    assemble_finding_provenance,
    temporal_change_provenance,
)


def test_assemble_finding_provenance_cites_required_fields():
    observation = SimpleNamespace(
        id="obs-1",
        flight_id="flight-1",
        run_id="run-1",
        georef_status="resolved",
        geometry_geojson={"type": "Point", "coordinates": [4.3, 50.8]},
        model_version="weed-v3",
        review_state="confirmed",
        review_label="weed",
        reviewed_at=datetime(2026, 8, 23, tzinfo=UTC),
        provenance={
            "aggregation_version": "agriculture-aggregation.v1",
            "analysis_run_id": "run-1",
            "inference_jobs": [
                {
                    "source_video_id": "video-9",
                    "model_hash": "abc123",
                    "inference_profile": {"profile_digest": "digest-1"},
                }
            ],
        },
    )
    citation = assemble_finding_provenance(
        observation=observation,
        evidence_assets=[
            {
                "media_id": "media-4",
                "frame_index": 42,
                "timestamp_seconds": 8.25,
                "source_video_id": "video-9",
            }
        ],
    )
    assert citation["version"] == PROVENANCE_CONTRACT_VERSION
    assert citation["flight_id"] == "flight-1"
    assert citation["run_id"] == "run-1"
    assert citation["media_id"] == "media-4"
    assert citation["source_video_id"] == "video-9"
    assert citation["timestamp_seconds"] == 8.25
    assert citation["frame_index"] == 42
    assert citation["geolocation"]["georef_status"] == "resolved"
    assert citation["model_version"] == "weed-v3"
    assert citation["model_checksum"] == "abc123"
    assert citation["inference_profile"]["profile_digest"] == "digest-1"
    assert citation["aggregation_version"] == "agriculture-aggregation.v1"
    assert citation["reviewer_decision"]["review_state"] == "confirmed"
    assert citation["reviewer_decision"]["reviewed_at"].startswith("2026-08-23")


def test_temporal_change_provenance_cites_current_and_reference():
    current = SimpleNamespace(
        flight_id="f2",
        run_id="r2",
        provenance={},
        georef_status="resolved",
        geometry_geojson={},
        model_version="m2",
        review_state="unreviewed",
        review_label=None,
        reviewed_at=None,
    )
    previous = SimpleNamespace(
        flight_id="f1",
        run_id="r1",
        provenance={},
        georef_status="resolved",
        geometry_geojson={},
        model_version="m1",
        review_state="confirmed",
        review_label=None,
        reviewed_at=None,
    )
    payload = temporal_change_provenance(current=current, previous=previous)
    assert payload["finding_provenance"]["flight_id"] == "f2"
    assert payload["reference_finding_provenance"]["flight_id"] == "f1"
    assert payload["reference_finding_provenance"]["reviewer_decision"][
        "review_state"
    ] == "confirmed"
