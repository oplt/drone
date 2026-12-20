from __future__ import annotations

from datetime import UTC, datetime
from typing import cast

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.platform.identity.models import User
from backend.modules.vision.models.application_base import (
    VisionApplicationBase,
    VisionConflict,
    VisionNotFound,
    VisionValidationError,
    VisionWorkerUnavailable,
)
from backend.modules.vision.models.models import (
    DatasetImage,
    DatasetVersion,
    VisionPrelabelJob,
    VisionProject,
)
from backend.modules.vision.models.prelabel_queue import (
    VisionPrelabelQueueError,
    vision_prelabel_queue,
)
from backend.modules.vision.models.repository import VisionRepository
from backend.modules.vision.models.schemas import PrelabelJobOut, PrelabelRequest


class PrelabelOperations:
    @staticmethod
    async def _enqueue_prelabel_job(db: AsyncSession, job: VisionPrelabelJob) -> PrelabelJobOut:
        try:
            job.task_id = vision_prelabel_queue.enqueue(job.id)
            await db.commit()
        except VisionPrelabelQueueError as exc:
            job.status = "failed"
            job.error = str(exc)
            job.finished_at = datetime.now(UTC)
            await db.commit()
            raise VisionWorkerUnavailable(str(exc)) from exc
        await db.refresh(job)
        return PrelabelJobOut.model_validate(job)

    async def create_prelabel_job(
        self,
        db: AsyncSession,
        image_id: str,
        payload: PrelabelRequest,
        user: User,
    ) -> PrelabelJobOut:
        repo = VisionRepository(db)
        image = await repo.get_image(image_id, user)
        model_version = await repo.get_model_version(payload.model_version_id, user)
        if image is None or model_version is None:
            raise VisionNotFound("Dataset image or model version not found")
        cast(VisionApplicationBase, self)._assert_mutable(image.dataset)
        if image.annotation_status == "reviewed":
            raise VisionConflict("Reviewed images must be reopened before generating proposals")
        if model_version.model.project_id != image.dataset.project_id:
            raise VisionValidationError("Model version does not belong to this labeling project")
        if model_version.status not in {"candidate", "production"}:
            raise VisionValidationError("Only candidate or production models can propose labels")
        if not model_version.checksum:
            raise VisionValidationError("Model artifact checksum is unavailable")
        expected_revision = image.annotation_revision
        resolved_model_version_id = model_version.id
        existing = await db.scalar(
            select(VisionPrelabelJob).where(
                VisionPrelabelJob.image_id == image_id,
                VisionPrelabelJob.model_version_id == resolved_model_version_id,
                VisionPrelabelJob.expected_revision == expected_revision,
            )
        )
        if existing is not None:
            if existing.status != "failed":
                return PrelabelJobOut.model_validate(existing)
            existing.status = "queued"
            existing.confidence_threshold = payload.confidence_threshold
            existing.max_proposals = payload.max_proposals
            existing.error = None
            existing.started_at = None
            existing.finished_at = None
            await db.commit()
            return await self._enqueue_prelabel_job(db, existing)
        job = VisionPrelabelJob(
            image_id=image_id,
            model_version_id=resolved_model_version_id,
            expected_revision=expected_revision,
            confidence_threshold=payload.confidence_threshold,
            max_proposals=payload.max_proposals,
            requested_by_user_id=user.id,
        )
        db.add(job)
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            raced = await db.scalar(
                select(VisionPrelabelJob).where(
                    VisionPrelabelJob.image_id == image_id,
                    VisionPrelabelJob.model_version_id == resolved_model_version_id,
                    VisionPrelabelJob.expected_revision == expected_revision,
                )
            )
            if raced is None:
                raise
            return PrelabelJobOut.model_validate(raced)
        return await self._enqueue_prelabel_job(db, job)

    async def get_prelabel_job(self, db: AsyncSession, job_id: str, user: User) -> PrelabelJobOut:
        job = await db.scalar(
            select(VisionPrelabelJob)
            .join(DatasetImage, DatasetImage.id == VisionPrelabelJob.image_id)
            .join(DatasetVersion, DatasetVersion.id == DatasetImage.dataset_id)
            .join(VisionProject, VisionProject.id == DatasetVersion.project_id)
            .where(
                VisionPrelabelJob.id == job_id,
                VisionRepository.project_visible_to(user),
            )
        )
        if job is None:
            raise VisionNotFound("Pre-labeling job not found")
        return PrelabelJobOut.model_validate(job)
