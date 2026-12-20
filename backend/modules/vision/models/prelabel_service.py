from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import cv2
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.core.database.session import Session
from backend.infrastructure.runtime.blocking import run_blocking
from backend.modules.vision.inference.service.detector import YoloFrameDetector
from backend.modules.vision.models.dataset_ingestion_operations import (
    DatasetIngestionOperations,
)
from backend.modules.vision.models.models import (
    Annotation,
    DatasetImage,
    DatasetVersion,
    ModelVersion,
    VisionModel,
    VisionPrelabelJob,
    VisionProject,
)
from backend.modules.vision.models.service.storage import vision_storage


@dataclass(frozen=True)
class PrelabelInputs:
    image_path: Path
    model_path: Path
    model_version_id: str
    model_checksum: str
    model_name: str
    confidence_threshold: float
    max_proposals: int
    classes: tuple[tuple[str, str], ...]


def _normalize_label(value: str) -> str:
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def _intersection_over_union(left: dict[str, Any], right: Annotation) -> float:
    x1 = max(float(left["x1"]), right.x1)
    y1 = max(float(left["y1"]), right.y1)
    x2 = min(float(left["x2"]), right.x2)
    y2 = min(float(left["y2"]), right.y2)
    intersection = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    if intersection == 0:
        return 0.0
    left_area = (float(left["x2"]) - float(left["x1"])) * (float(left["y2"]) - float(left["y1"]))
    right_area = (right.x2 - right.x1) * (right.y2 - right.y1)
    return float(intersection / max(left_area + right_area - intersection, 1e-9))


def _predict(inputs: PrelabelInputs) -> list[dict[str, Any]]:
    frame = cv2.imread(str(inputs.image_path), cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Dataset image could not be decoded")
    detector = YoloFrameDetector(
        inputs.model_name,
        confidence_threshold=inputs.confidence_threshold,
        model_path=inputs.model_path,
        expected_checksum=inputs.model_checksum,
    )
    class_by_name = {_normalize_label(name): class_id for class_id, name in inputs.classes}
    proposals = []
    for detection in detector.predict(frame):
        class_id = class_by_name.get(_normalize_label(detection.label))
        if class_id is None:
            raw_index = detection.raw.get("class_id")
            if isinstance(raw_index, int) and 0 <= raw_index < len(inputs.classes):
                class_id = inputs.classes[raw_index][0]
        if class_id is None:
            continue
        proposal = {
            "class_id": class_id,
            "x1": max(0.0, detection.x1),
            "y1": max(0.0, detection.y1),
            "x2": min(float(frame.shape[1]), detection.x2),
            "y2": min(float(frame.shape[0]), detection.y2),
            "confidence": detection.confidence,
        }
        if proposal["x2"] > proposal["x1"] and proposal["y2"] > proposal["y1"]:
            proposals.append(proposal)
    return sorted(proposals, key=lambda item: item["confidence"], reverse=True)[
        : inputs.max_proposals
    ]


async def _claim_prelabel_job(job_id: str) -> PrelabelInputs | None:
    async with Session() as db:
        job = await db.scalar(
            select(VisionPrelabelJob)
            .options(
                selectinload(VisionPrelabelJob.image)
                .selectinload(DatasetImage.dataset)
                .selectinload(DatasetVersion.project)
                .selectinload(VisionProject.classes),
                selectinload(VisionPrelabelJob.image).selectinload(DatasetImage.storage_object),
                selectinload(VisionPrelabelJob.model_version).selectinload(
                    ModelVersion.storage_object
                ),
                selectinload(VisionPrelabelJob.model_version)
                .selectinload(ModelVersion.model)
                .selectinload(VisionModel.project),
            )
            .where(VisionPrelabelJob.id == job_id)
            .with_for_update()
        )
        if job is None:
            raise ValueError("Pre-labeling job not found")
        if job.status == "completed":
            return None
        if job.image.annotation_revision != job.expected_revision:
            job.status = "failed"
            job.error = "Image annotations changed before proposals were generated"
            job.finished_at = datetime.now(UTC)
            await db.commit()
            return None
        job.status = "running"
        job.started_at = job.started_at or datetime.now(UTC)
        job.error = None
        await db.commit()
        image_path = vision_storage.resolve_registered(
            backend_key=(
                job.image.storage_object.backend_key if job.image.storage_object else None
            ),
            legacy_uri=job.image.storage_uri,
        )
        model_path = vision_storage.resolve_registered(
            backend_key=(
                job.model_version.storage_object.backend_key
                if job.model_version.storage_object
                else None
            ),
            legacy_uri=job.model_version.weights_uri,
        )
        project_classes = tuple(
            (item.id, item.name)
            for item in sorted(job.image.dataset.project.classes, key=lambda item: item.class_index)
        )
        return PrelabelInputs(
            image_path=image_path,
            model_path=model_path,
            model_version_id=job.model_version.id,
            model_checksum=job.model_version.checksum,
            model_name=f"{job.model_version.model.name}:v{job.model_version.version}",
            confidence_threshold=job.confidence_threshold,
            max_proposals=job.max_proposals,
            classes=project_classes,
        )


async def run_prelabel_job(job_id: str) -> dict[str, Any]:
    inputs = await _claim_prelabel_job(job_id)
    if inputs is None:
        return {"job_id": job_id, "status": "unchanged"}
    proposals = await run_blocking(
        _predict,
        inputs,
        boundary="gpu",
        operation="vision_model_assisted_prelabel",
        timeout_s=900.0,
    )
    async with Session() as db:
        job = await db.scalar(
            select(VisionPrelabelJob)
            .options(
                selectinload(VisionPrelabelJob.image).selectinload(DatasetImage.annotations),
                selectinload(VisionPrelabelJob.image).selectinload(DatasetImage.dataset),
            )
            .where(VisionPrelabelJob.id == job_id)
            .with_for_update()
        )
        if job is None:
            raise ValueError("Pre-labeling job not found")
        image = await db.scalar(
            select(DatasetImage)
            .options(
                selectinload(DatasetImage.annotations),
                selectinload(DatasetImage.dataset),
            )
            .where(DatasetImage.id == job.image_id)
            .with_for_update()
        )
        if image is None:
            raise ValueError("Dataset image not found")
        if image.annotation_revision != job.expected_revision:
            job.status = "failed"
            job.error = "Image annotations changed while proposals were being generated"
            job.finished_at = datetime.now(UTC)
            await db.commit()
            return {"job_id": job_id, "status": "failed"}
        retained = [item for item in image.annotations if item.proposal_state != "proposed"]
        accepted = [
            item
            for item in proposals
            if not any(
                prior.class_id == item["class_id"] and _intersection_over_union(item, prior) >= 0.8
                for prior in retained
            )
        ]
        image.annotations[:] = retained
        generated_at = datetime.now(UTC)
        image.annotations.extend(
            Annotation(
                image_id=image.id,
                source="auto",
                proposal_state="proposed",
                proposal_model_version_id=inputs.model_version_id,
                proposal_model_checksum=inputs.model_checksum,
                proposal_generated_at=generated_at,
                **proposal,
            )
            for proposal in accepted
        )
        image.annotation_revision += 1
        image.annotation_status = "labeled" if image.annotations else "unlabeled"
        job.status = "completed"
        job.proposal_count = len(accepted)
        job.finished_at = generated_at
        refresher = DatasetIngestionOperations()
        refresher.storage = vision_storage
        await refresher._refresh_dataset(db, image.dataset)
        await db.commit()
        return {"job_id": job_id, "status": "completed", "proposal_count": len(accepted)}


async def fail_prelabel_job(job_id: str, error: str) -> None:
    async with Session() as db:
        job = await db.get(VisionPrelabelJob, job_id)
        if job is None or job.status == "completed":
            return
        job.status = "failed"
        job.error = error[:4000]
        job.finished_at = datetime.now(UTC)
        await db.commit()
