from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
from pydantic import ValidationError

from backend.entrypoints.workers.celery_app import celery_app
from backend.modules.vision_models import prelabel_service
from backend.modules.vision_models.models import Annotation, VisionPrelabelJob
from backend.modules.vision_models.schemas import PrelabelRequest


def test_prelabel_contract_is_bounded_and_worker_is_gpu_routed() -> None:
    with pytest.raises(ValidationError):
        PrelabelRequest(model_version_id="model-1", confidence_threshold=0)
    with pytest.raises(ValidationError):
        PrelabelRequest(model_version_id="model-1", max_proposals=1001)

    assert "vision_models.prelabel_image" in celery_app.tasks
    assert (
        celery_app.conf.task_routes["vision_models.prelabel_image"]["queue"]
        == celery_app.conf.task_routes["video_analysis.process_job"]["queue"]
    )


def test_proposal_provenance_is_persisted_explicitly() -> None:
    annotation_columns = Annotation.__table__.columns
    assert {
        "proposal_state",
        "proposal_model_version_id",
        "proposal_model_checksum",
        "proposal_generated_at",
    }.issubset(annotation_columns.keys())
    assert VisionPrelabelJob.__table__.columns["expected_revision"].nullable is False


def test_build_yolo_dataset_skips_proposed_annotations(tmp_path):
    from backend.modules.vision_models.service.dataset_service import build_yolo_dataset

    image = SimpleNamespace(
        id="img-1",
        selected=True,
        split="train",
        width=100,
        height=100,
        storage_uri="file:///tmp/img.jpg",
        storage_object=None,
        annotations=[
            SimpleNamespace(
                class_id="class-1",
                x1=10,
                y1=10,
                x2=20,
                y2=20,
                proposal_state="proposed",
            ),
            SimpleNamespace(
                class_id="class-1",
                x1=30,
                y1=30,
                x2=40,
                y2=40,
                proposal_state="accepted",
            ),
        ],
    )
    classes = [SimpleNamespace(id="class-1", class_index=0, name="weed")]
    storage = SimpleNamespace(
        resolve_registered=lambda **_kwargs: tmp_path / "img.jpg",
        project_path=lambda *_args, **_kwargs: tmp_path,
    )
    (tmp_path / "img.jpg").write_bytes(b"fake")
    config_path = build_yolo_dataset(
        project_id="project-1",
        dataset=SimpleNamespace(version=1),
        images=[image],
        classes=classes,
        output_dir=tmp_path / "export",
        storage=storage,
    )
    labels = (tmp_path / "export" / "labels" / "train" / "img-1.txt").read_text()
    assert labels.count("\n") == 0
    assert "0.35000000" in labels
    assert config_path.exists()


def test_prelabel_prediction_maps_project_classes_and_limits_results(monkeypatch) -> None:
    detections = [
        SimpleNamespace(
            label="weed",
            confidence=confidence,
            x1=1,
            y1=2,
            x2=20,
            y2=30,
            raw={"class_id": 0},
        )
        for confidence in (0.4, 0.9)
    ]

    class Detector:
        def __init__(self, *_args, **_kwargs):
            pass

        def predict(self, _frame):
            return detections

    monkeypatch.setattr(prelabel_service.cv2, "imread", lambda *_args: np.zeros((40, 50, 3)))
    monkeypatch.setattr(prelabel_service, "YoloFrameDetector", Detector)
    inputs = prelabel_service.PrelabelInputs(
        image_path=SimpleNamespace(),
        model_path=SimpleNamespace(),
        model_version_id="version-1",
        model_checksum="a" * 64,
        model_name="weed:v1",
        confidence_threshold=0.35,
        max_proposals=1,
        classes=(("class-1", "weed"),),
    )

    assert prelabel_service._predict(inputs) == [
        {
            "class_id": "class-1",
            "x1": 1,
            "y1": 2,
            "x2": 20,
            "y2": 30,
            "confidence": 0.9,
        }
    ]


def test_existing_human_box_suppresses_near_duplicate_proposal() -> None:
    prior = SimpleNamespace(x1=0.0, y1=0.0, x2=10.0, y2=10.0)
    proposal = {"x1": 0.5, "y1": 0.5, "x2": 10.0, "y2": 10.0}
    assert prelabel_service._intersection_over_union(proposal, prior) > 0.8
