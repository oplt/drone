"""Characterization of agriculture analysis orchestration public surface."""

from backend.modules.agriculture.analysis_orchestration import (
    AgricultureAnalysisOrchestration,
    AgricultureAnalysisReadinessError,
    agriculture_analysis_orchestration,
)


def test_orchestration_public_surface_is_stable():
    assert isinstance(
        agriculture_analysis_orchestration, AgricultureAnalysisOrchestration
    )
    for name in (
        "readiness",
        "resolve_request",
        "ensure_video_jobs",
        "ensure_run_video_jobs",
        "prerequisite_state",
    ):
        assert callable(getattr(agriculture_analysis_orchestration, name))


def test_readiness_error_carries_catalog_and_unavailable_ids():
    readiness = {"catalog_version": "agriculture-capabilities.v2", "ready": False}
    error = AgricultureAnalysisReadinessError(readiness, ["stand_count"])
    assert error.readiness is readiness
    assert error.unavailable == ["stand_count"]
    assert "not ready" in str(error)
