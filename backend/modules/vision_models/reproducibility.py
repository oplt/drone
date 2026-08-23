"""Immutable lineage fingerprints for reproducible vision model versions."""

from __future__ import annotations

from typing import Any

from backend.modules.vision_models.dataset_models import DatasetVersion
from backend.modules.vision_models.training_models import ModelVersion, TrainingRun

POLICY_VERSION = "vision-reproducibility.v1"


def build_reproducibility_fingerprint(
    *,
    version: ModelVersion,
    dataset: DatasetVersion | None,
    training_run: TrainingRun | None,
    policy_version: str = POLICY_VERSION,
) -> dict[str, Any]:
    config = (
        dict(getattr(training_run, "config", None) or {})
        if training_run is not None
        else {}
    )
    return {
        "policy_version": policy_version,
        "training_run_id": version.training_run_id,
        "dataset_id": version.dataset_id,
        "dataset_version": getattr(dataset, "version", None) if dataset is not None else None,
        "dataset_manifest_checksum": (
            getattr(dataset, "manifest_checksum", None) if dataset is not None else None
        ),
        "dataset_status": getattr(dataset, "status", None) if dataset is not None else None,
        "artifact_checksum": version.checksum,
        "weights_uri": version.weights_uri,
        "trainer": getattr(training_run, "trainer", None) if training_run is not None else None,
        "base_model": getattr(training_run, "base_model", None) if training_run is not None else None,
        "preset": getattr(training_run, "preset", None) if training_run is not None else None,
        "architecture": version.architecture,
        "capability_id": getattr(getattr(version.model, "project", None), "capability_id", None),
        "classes": list(version.classes or []),
        "config_snapshot": {
            "epochs": getattr(training_run, "epochs", None) if training_run is not None else config.get("epochs"),
            "image_size": (
                getattr(training_run, "image_size", None)
                if training_run is not None
                else config.get("image_size")
            ),
            "batch_size": (
                getattr(training_run, "batch_size", None)
                if training_run is not None
                else config.get("batch_size")
            ),
            "device": getattr(training_run, "device", None) if training_run is not None else config.get("device"),
            "dataset_checksum": config.get("dataset_checksum"),
            "dataset_manifest_checksum": config.get("dataset_manifest_checksum"),
        },
    }


def build_model_lineage(
    *,
    version: ModelVersion,
    dataset: DatasetVersion | None,
    training_run: TrainingRun | None,
) -> dict[str, Any]:
    fingerprint = version.metrics.get("reproducibility_fingerprint") or build_reproducibility_fingerprint(
        version=version,
        dataset=dataset,
        training_run=training_run,
    )
    return {
        "model_version_id": version.id,
        "model_id": version.model_id,
        "status": version.status,
        "version": version.version,
        "reproducibility_fingerprint": fingerprint,
        "deployment_audit": list(version.metrics.get("deployment_audit") or []),
        "evaluation_summary": dict(version.metrics.get("summary") or {}),
    }
