"""Field evolution intelligence derived from comparable repeat flights."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from backend.modules.agriculture.field_evolution import (
    classify_family,
    derive_state,
    family_narrative,
    overlapping_area_m2,
)
from backend.modules.agriculture.field_evolution_build import build_evolution

POLY = {
    "type": "Polygon",
    "coordinates": [[[4.0, 50.0], [4.002, 50.0], [4.002, 50.002], [4.0, 50.002], [4.0, 50.0]]],
}
T0 = datetime(2026, 5, 1, tzinfo=UTC)


def _flight(identifier: str, hours: int = 0, **overrides):
    base = dict(
        id=identifier,
        field_id=7,
        status="published",
        created_at=T0 + timedelta(hours=hours),
        season="2026",
        profile_snapshot={"crop_type": "maize", "growth_stage": "V6", "sensor_inventory": ["rgb"]},
        quality_summary={"status": "pass", "score": 0.92},
        input_manifest={},
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _run(identifier: str, **overrides):
    base = dict(
        id=identifier, model_versions={"detector": "v1"}, calibration_versions={"rgb": "cal-1"}
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _obs(identifier: str, observation_type: str, area: float, geometry=None, **overrides):
    base = dict(
        id=identifier,
        observation_type=observation_type,
        geometry_geojson=geometry or POLY,
        area_m2=area,
        severity=0.6,
        confidence=0.85,
        review_state="confirmed",
        evidence_ids=[identifier],
        merged_into_id=None,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _layer():
    return SimpleNamespace(
        geojson={
            "type": "FeatureCollection",
            "features": [{"type": "Feature", "geometry": POLY, "properties": {}}],
        }
    )


def _profile(**overrides):
    base = dict(
        crop_type="maize",
        variety="DKC",
        season="2026",
        growth_stage="V6",
        expected_plant_spacing_m=0.2,
        stand_gap_multiplier=1.75,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _zone(**overrides):
    base = dict(
        id="zone-1",
        name="North weeds",
        category="weed_control",
        flight_id="f1",
        geometry_geojson=POLY,
        reviewed_at=T0 + timedelta(hours=2),
        created_at=T0 + timedelta(hours=1),
        source_observation_ids=["w1"],
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def test_classify_family_maps_operational_types():
    assert classify_family("weed") == "weed_pressure"
    assert classify_family("weed_detection") == "weed_pressure"
    assert classify_family("stand_gap") == "stand_gap"
    assert classify_family("emergence_issue") == "stand_gap"
    assert classify_family("abnormal_crop_health_signature") == "anomaly"
    assert classify_family("stand_count") is None


def test_derive_state_covers_task_examples():
    assert derive_state(previous_area=10, current_area=15, changes=[]) == "expanding"
    assert derive_state(previous_area=10, current_area=7, changes=[]) == "shrinking"
    assert (
        derive_state(previous_area=10, current_area=10.5, changes=[{"state": "stable"}])
        == "persisting"
    )
    assert (
        derive_state(previous_area=8, current_area=0, changes=[{"state": "resolved"}])
        == "resolving"
    )
    assert (
        derive_state(previous_area=0, current_area=4, changes=[{"state": "new"}])
        == "newly_appearing"
    )


def test_field_evolution_reports_weed_expansion_with_provenance_and_crop_context():
    flights = [_flight("f1"), _flight("f2", hours=24)]
    result = build_evolution(
        field_id=7,
        profile=_profile(),
        flights=flights,
        runs={"f1": _run("r1"), "f2": _run("r2")},
        layers={"f1": _layer(), "f2": _layer()},
        observations={
            "f1": [_obs("w1", "weed", 10.0), _obs("g1", "stand_gap", 8.0)],
            "f2": [
                _obs("w2", "weed", 15.0),
                _obs("g2", "stand_gap", 8.0),
                _obs("a1", "abnormal_crop_health_signature", 4.0),
            ],
        },
        zones=[],
        alignments={("f2", "f1"): SimpleNamespace(id="cmp-1")},
    )
    by_family = {row["family"]: row for row in result["families"]}
    assert result["crop_context"]["crop_type"] == "maize"
    assert result["crop_context"]["complete"] is True
    assert result["comparable_flight_count"] == 2
    assert by_family["weed_pressure"]["state"] == "expanding"
    assert "expanded 50%" in by_family["weed_pressure"]["narrative"]
    assert by_family["weed_pressure"]["provenance"]["comparison_id"] == "cmp-1"
    assert by_family["weed_pressure"]["provenance"]["source_runs"] == {
        "current": "r2",
        "reference": "r1",
    }
    assert by_family["weed_pressure"]["uncertainty"]["not_agronomic_diagnosis"] is True
    assert by_family["stand_gap"]["state"] == "persisting"
    assert by_family["anomaly"]["state"] == "newly_appearing"
    assert "newly appeared" in by_family["anomaly"]["narrative"]


def test_incompatible_model_contract_is_a_gap_not_an_exact_change():
    result = build_evolution(
        field_id=7,
        profile=_profile(),
        flights=[_flight("f1"), _flight("f2", hours=24)],
        runs={"f1": _run("r1"), "f2": _run("r2", model_versions={"detector": "v2"})},
        layers={"f1": _layer(), "f2": _layer()},
        observations={"f1": [_obs("w1", "weed", 10.0)], "f2": [_obs("w2", "weed", 20.0)]},
        zones=[],
        alignments={},
    )
    weed = next(row for row in result["families"] if row["family"] == "weed_pressure")
    assert weed["state"] == "insufficient_data"
    assert "needs another comparable flight" in weed["narrative"]
    assert result["gaps"][0]["status"] == "incompatible"
    assert "model_release_mismatch" in result["gaps"][0]["blockers"]
    assert result["uncertainty"]["incompatible_pairs_excluded"] is True


def test_rejected_observations_are_excluded_from_evolution_area():
    result = build_evolution(
        field_id=7,
        profile=_profile(),
        flights=[_flight("f1"), _flight("f2", hours=24)],
        runs={"f1": _run("r1"), "f2": _run("r2")},
        layers={"f1": _layer(), "f2": _layer()},
        observations={
            "f1": [_obs("w1", "weed", 10.0)],
            "f2": [_obs("w2", "weed", 10.0), _obs("w3", "weed", 50.0, review_state="rejected")],
        },
        zones=[],
        alignments={},
    )
    weed = next(row for row in result["families"] if row["family"] == "weed_pressure")
    assert weed["state"] == "persisting"
    assert weed["series"][-1]["area_m2"] == 10.0


def test_intervention_outcome_improved_when_follow_up_area_drops():
    result = build_evolution(
        field_id=7,
        profile=_profile(),
        flights=[_flight("f1"), _flight("f2", hours=48)],
        runs={"f1": _run("r1"), "f2": _run("r2")},
        layers={"f1": _layer(), "f2": _layer()},
        observations={"f1": [_obs("w1", "weed", 10.0)], "f2": [_obs("w2", "weed", 4.0)]},
        zones=[_zone()],
        alignments={},
    )
    outcome = result["intervention_outcomes"][0]
    assert outcome["outcome"] == "improved"
    assert outcome["family"] == "weed_pressure"
    assert outcome["follow_up_flight_id"] == "f2"
    assert outcome["uncertainty"]["not_causal_proof"] is True
    assert outcome["provenance"]["source_observation_ids"] == ["w1"]


def test_intervention_outcome_waits_for_follow_up_flight():
    result = build_evolution(
        field_id=7,
        profile=_profile(),
        flights=[_flight("f1")],
        runs={"f1": _run("r1")},
        layers={"f1": _layer()},
        observations={"f1": [_obs("w1", "weed", 10.0)]},
        zones=[_zone()],
        alignments={},
    )
    assert result["intervention_outcomes"][0]["outcome"] == "insufficient_followup"


def test_intervention_source_outside_comparable_set_is_incomparable():
    result = build_evolution(
        field_id=7,
        profile=_profile(),
        flights=[_flight("f1"), _flight("f2", hours=48)],
        runs={"f1": _run("r1"), "f2": _run("r2")},
        layers={"f1": _layer(), "f2": _layer()},
        observations={"f1": [_obs("w1", "weed", 10.0)], "f2": [_obs("w2", "weed", 4.0)]},
        zones=[_zone(flight_id="missing")],
        alignments={},
    )
    outcome = result["intervention_outcomes"][0]
    assert outcome["outcome"] == "incomparable"
    assert "source_flight_not_comparable" in outcome["uncertainty"]["blockers"]


def test_overlapping_area_uses_intersection_ratio():
    half = {
        "type": "Polygon",
        "coordinates": [[[4.0, 50.0], [4.001, 50.0], [4.001, 50.002], [4.0, 50.002], [4.0, 50.0]]],
    }
    area = overlapping_area_m2(half, [_obs("w1", "weed", 10.0)], "weed_pressure")
    assert 4.0 < area < 6.0


def test_narrative_does_not_claim_diagnosis():
    text = family_narrative("weed_pressure", "expanding", delta_pct=24.2, current_area=12.0)
    assert text == "Weed pressure expanded 24% since previous comparable flight."
