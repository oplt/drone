from backend.modules.agriculture.export_governance import filter_verified_report_features
from backend.modules.agriculture.p5_service import AgricultureSafetyService
from backend.modules.agriculture.report_service import build_report_snapshot


def test_filter_verified_report_features_excludes_unreviewed():
    features = [
        {
            "type": "Feature",
            "properties": {"id": "obs-1", "review_state": "unreviewed"},
        },
        {
            "type": "Feature",
            "properties": {"id": "obs-2", "review_state": "confirmed"},
        },
    ]
    verified = filter_verified_report_features(features)
    assert [item["properties"]["id"] for item in verified] == ["obs-2"]


def test_report_snapshot_keeps_unreviewed_in_summary_only():
    from types import SimpleNamespace

    run = SimpleNamespace(
        id="run-1",
        flight_id="flight-1",
        status="review",
        progress=1.0,
        quality_gate={},
        counters={},
        model_versions={},
        calibration_versions={},
    )
    observation = SimpleNamespace(
        id="observation-1",
        observation_type="weed",
        review_state="unreviewed",
        geometry_geojson={"type": "Point", "coordinates": [1, 2]},
        severity=0.8,
        confidence=0.7,
        model_version="m1",
        source_ids=[],
        uncertainty={},
        flight_id="flight-1",
        run_id="run-1",
    )
    snapshot, _ = build_report_snapshot(
        run=run, observations=[observation], layers=[], template_key="standard"
    )
    assert snapshot["summary"]["observation_count"] == 1
    assert snapshot["summary"]["unreviewed_count"] == 1
    assert snapshot["features"] == []


def test_create_export_report_rejects_unverified_snapshot_features():
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    service = AgricultureSafetyService()
    run = SimpleNamespace(id="run-1")
    flight = SimpleNamespace(id="flight-1", field_id=1, input_manifest={})
    snapshot = SimpleNamespace(
        id="snap-1",
        run_id="run-1",
        org_id=1,
        template_key="standard",
        template_version="1.0",
        snapshot_json={
            "features": [
                {
                    "type": "Feature",
                    "geometry": {},
                    "properties": {"id": "obs-1", "review_state": "unreviewed"},
                }
            ],
            "summary": {},
        },
    )
    db = SimpleNamespace(get=AsyncMock(return_value=snapshot))

    async def _run():
        try:
            await service.create_export(
                db,
                run=run,
                flight=flight,
                request={"artifact_kind": "report", "format": "geojson", "source_id": "snap-1"},
                user_id=1,
                org_id=1,
            )
        except ValueError as exc:
            return str(exc)
        return None

    assert asyncio.run(_run()) == "verified_report_features_required"
