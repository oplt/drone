"""Phase 11 packs, outcome learning, sync conflicts, and closed-loop fail-safe."""

from types import SimpleNamespace

from backend.entrypoints.api.app import app
from backend.modules.agriculture.closed_loop import (
    DIGITAL_KINDS,
    build_closed_loop,
    digital_execution_allowed,
    is_physical_action,
)
from backend.modules.agriculture.field_sync import conflict_payload
from backend.modules.agriculture.outcome_learning import build_learning, classify_signal
from backend.modules.agriculture.solution_packs import (
    SOLUTION_PACKS,
    assigned_pack_id,
    catalog_out,
    get_pack,
    merge_pack_metadata,
    pack_capability_ids,
)


def test_solution_packs_cover_required_programs():
    assert set(SOLUTION_PACKS) == {
        "corn_stand_establishment",
        "orchard_fruit_counting",
        "vineyard_canopy_stress",
        "weed_scouting",
    }
    weed = get_pack("weed_scouting")
    assert weed is not None
    assert "weed_detection" in weed.capability_ids
    assert "stand_count" not in pack_capability_ids("weed_scouting")
    assert any(item["id"] == "corn_stand_establishment" for item in catalog_out())
    profile = SimpleNamespace(metadata_json={"solution_pack_id": "weed_scouting"})
    assert assigned_pack_id(profile) == "weed_scouting"
    assert merge_pack_metadata({"keep": 1}, "weed_scouting")["keep"] == 1
    assert "solution_pack_id" not in merge_pack_metadata(
        {"solution_pack_id": "weed_scouting"}, None
    )


def test_learning_signals_never_claim_causality_or_retrain():
    assert classify_signal(
        zone_outcome="improved",
        field_status="treated",
        action_state="approved",
    ) == "helped"
    assert classify_signal(
        zone_outcome="worsened",
        field_status="treated",
        action_state="succeeded",
    ) == "not_helped"
    assert classify_signal(
        zone_outcome="improved",
        field_status=None,
        action_state=None,
    ) == "inconclusive"
    assert classify_signal(
        zone_outcome="unchanged",
        field_status="false_positive",
        action_state="approved",
    ) == "model_error"
    payload = build_learning(
        field_id=9,
        intervention_outcomes=[
            {
                "zone_id": "z1",
                "name": "North weeds",
                "family": "weed_pressure",
                "outcome": "improved",
                "follow_up_flight_id": "f2",
                "uncertainty": {},
                "provenance": {"source_observation_ids": ["obs-1"]},
            }
        ],
        field_outcomes=[
            SimpleNamespace(
                observation_id="obs-1",
                outcome_status="treated",
                created_at="2026-06-02",
            )
        ],
        actions=[
            SimpleNamespace(
                id="act-1",
                state="approved",
                action_kind="agriculture.intervention_proposal",
                created_at="2026-06-01",
                observation_refs=[{"finding_id": "obs-1"}],
            )
        ],
    )
    assert payload["rows"][0]["signal"] == "helped"
    assert payload["feedback"]["auto_retrain"] is False
    assert payload["uncertainty"]["not_causal_proof"] is True


def test_sync_conflict_payload_is_explicit():
    row = conflict_payload(
        op_id="op-1",
        kind="observation_review",
        target_id="obs-1",
        reason="review_state_conflict",
        server_state={"review_state": "confirmed"},
        client_expected={"review_state": "unreviewed", "status": "rejected"},
    )
    assert row["reason"] == "review_state_conflict"
    assert row["server_state"]["review_state"] != row["client_expected"]["status"]


def test_closed_loop_refuses_physical_actuation():
    assert is_physical_action("drone.command.execute") is True
    allowed, reason = digital_execution_allowed("drone.command.execute", "approved")
    assert allowed is False
    assert reason == "physical_actuation_denied"
    allowed, reason = digital_execution_allowed(
        "agriculture.intervention_proposal", "pending_approval"
    )
    assert allowed is False
    assert reason == "approval_required"
    allowed, reason = digital_execution_allowed(
        "agriculture.inspection_proposal", "approved"
    )
    assert allowed is True
    assert "agriculture.export_proposal" in DIGITAL_KINDS
    loop = build_closed_loop(
        field_id=3,
        verified_finding_count=2,
        proposals=[
            SimpleNamespace(
                id="a1",
                action_kind="agriculture.inspection_proposal",
                state="approved",
                risk_level="medium",
            )
        ],
        learning_summary={"helped": 1, "not_helped": 0, "inconclusive": 0, "model_error": 0},
        intervention_outcomes=[{"outcome": "improved"}],
    )
    assert loop["fail_safe"]["physical_actuation"] is False
    assert loop["fail_safe"]["drone_command_execute"] is False
    assert loop["proposals"][0]["execution_allowed"] is True
    assert {stage["id"] for stage in loop["stages"]} >= {
        "observation",
        "proposal",
        "approval",
        "execution",
        "learning",
    }


def test_phase11_routes_are_registered():
    paths = {route.path for route in app.routes}
    assert "/agriculture/solution-packs" in paths
    assert "/agriculture/fields/{field_id}/solution-pack" in paths
    assert "/agriculture/fields/{field_id}/outcome-learning" in paths
    assert "/agriculture/fields/{field_id}/outcome-learning/refresh" in paths
    assert "/agriculture/sync" in paths
    assert "/agriculture/fields/{field_id}/closed-loop" in paths
    assert "/agriculture/closed-loop/actions/{action_id}/execute" in paths
