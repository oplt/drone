from types import SimpleNamespace

from backend.modules.vision_models.release_policy import evaluate_release
from backend.modules.vision_models.reproducibility import (
    POLICY_VERSION,
    build_model_lineage,
    build_reproducibility_fingerprint,
)


def _version() -> SimpleNamespace:
    return SimpleNamespace(
        id="version-1",
        model_id="model-1",
        training_run_id="run-1",
        dataset_id="dataset-1",
        version=3,
        architecture="yolo26s.pt",
        checksum="a" * 64,
        weights_uri="vision://weights.pt",
        classes=["weed"],
        status="production",
        metrics={"summary": {"map50": 0.91}, "deployment_audit": []},
        model=SimpleNamespace(project=SimpleNamespace(capability_id="weed_detection")),
    )


def test_reproducibility_fingerprint_captures_immutable_lineage():
    version = _version()
    dataset = SimpleNamespace(
        version=2,
        manifest_checksum="b" * 64,
        status="locked",
    )
    training_run = SimpleNamespace(
        trainer="ultralytics",
        base_model="yolo26s.pt",
        preset="balanced",
        epochs=50,
        image_size=640,
        batch_size=8,
        device="cuda:0",
        config={"dataset_checksum": "c" * 64, "dataset_manifest_checksum": "b" * 64},
    )
    fingerprint = build_reproducibility_fingerprint(
        version=version,
        dataset=dataset,
        training_run=training_run,
    )
    assert fingerprint["policy_version"] == POLICY_VERSION
    assert fingerprint["artifact_checksum"] == "a" * 64
    assert fingerprint["dataset_manifest_checksum"] == "b" * 64
    assert fingerprint["dataset_status"] == "locked"
    assert fingerprint["config_snapshot"]["epochs"] == 50


def test_model_lineage_includes_fingerprint_and_audit():
    version = _version()
    version.metrics["reproducibility_fingerprint"] = {"artifact_checksum": "a" * 64}
    lineage = build_model_lineage(version=version, dataset=None, training_run=None)
    assert lineage["model_version_id"] == "version-1"
    assert lineage["reproducibility_fingerprint"]["artifact_checksum"] == "a" * 64


def test_evaluate_release_requires_locked_dataset():
    result = evaluate_release(
        status="candidate",
        metrics={"summary": {"map50": 0.8}},
        weights_uri="vision://weights.pt",
        checksum="a" * 64,
        capability_id="object_detection",
        minimum_map50=0.25,
        training_run_id="run-1",
        dataset_id="dataset-1",
        dataset_version=1,
        dataset_manifest_checksum="b" * 64,
        dataset_locked=False,
        test_count=4,
        artifact_verified=True,
    )
    assert not result.eligible
    assert any("locked" in reason for reason in result.reasons)
