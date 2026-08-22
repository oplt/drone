from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from backend.modules.vision_models.active_learning_service import (
    _evidence_fingerprint,
    score_candidate_signals,
)
from backend.modules.vision_models.learning_schemas import (
    CandidateDismissRequest,
    CandidateMaterializeRequest,
)
from backend.modules.vision_models.release_policy import evaluate_release
from backend.modules.vision_models.training_metrics import normalize_epoch_metrics


def test_candidate_score_is_bounded_and_explains_review_and_uncertainty() -> None:
    result = score_candidate_signals(
        confidence=0.2,
        review_state="relabelled",
        class_frequency=0.05,
        severity=0.8,
        uncertainty={"entropy": 0.9, "embedding_distance": 0.7},
        provenance={"model_disagreement": 0.8},
    )
    codes = {reason["code"] for reason in result.reasons}
    assert 0 <= result.score <= 1
    assert {"low_confidence", "relabel_correction", "model_disagreement"} <= codes
    assert all(reason["explanation"] for reason in result.reasons)


def test_bulk_candidate_actions_require_explicit_confirmation() -> None:
    with pytest.raises(ValidationError, match="Bulk dismissal"):
        CandidateDismissRequest(candidate_ids=["one", "two"], reason="not useful")
    with pytest.raises(ValidationError, match="Bulk import"):
        CandidateMaterializeRequest(candidate_ids=["one", "two"], target_project_id="project")


def test_candidate_fingerprint_controls_nearby_video_frames() -> None:
    observation = SimpleNamespace(id="observation")
    first = SimpleNamespace(source_video_id="video", timestamp_seconds=12.1, frame_index=360)
    nearby = SimpleNamespace(source_video_id="video", timestamp_seconds=12.9, frame_index=384)
    later = SimpleNamespace(source_video_id="video", timestamp_seconds=13.1, frame_index=393)
    assert _evidence_fingerprint(observation, first) == _evidence_fingerprint(observation, nearby)
    assert _evidence_fingerprint(observation, first) != _evidence_fingerprint(observation, later)


def test_epoch_metrics_normalize_ultralytics_names_and_missing_gpu() -> None:
    result = normalize_epoch_metrics(
        {
            "train/box_loss": 1.25,
            "val/box_loss": 1.5,
            "metrics/precision(B)": 0.8,
            "metrics/recall(B)": 0.7,
            "metrics/mAP50(B)": 0.75,
            "metrics/mAP50-95(B)": 0.5,
            "lr/pg0": 0.001,
        }
    )
    assert result["train_loss"] == pytest.approx(1.25)
    assert result["map50_95"] == pytest.approx(0.5)
    assert result["gpu_utilization"] is None


def test_release_policy_blocks_unreviewed_and_leaking_candidate() -> None:
    result = evaluate_release(
        status="candidate",
        metrics={"summary": {"map50": 0.8}},
        weights_uri="vision://weights.pt",
        checksum="a" * 64,
        capability_id="object_detection",
        minimum_map50=0.3,
        training_run_id="run",
        dataset_id="dataset",
        dataset_version=2,
        dataset_manifest_checksum="b" * 64,
        test_count=10,
        artifact_verified=True,
        reviewer_approved=False,
        leakage_unresolved=True,
    )
    assert result.eligible is False
    assert "reviewer approval is required" in result.reasons
    assert "dataset split leakage must be resolved" in result.reasons


def test_materialization_benchmark_preserves_checksum_and_reduces_peak_memory() -> None:
    path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "benchmarks"
        / "run_vision_materialization_memory_benchmark.py"
    )
    spec = importlib.util.spec_from_file_location("vision_materialization_benchmark", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    result = module.run_benchmark(image_count=2_000, annotations_per_image=5, page_size=100)
    assert result["checksum_preserved"] is True
    assert result["after"]["peak_bytes"] < result["before"]["peak_bytes"]
    assert result["peak_reduction_percent"] > 70
