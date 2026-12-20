from __future__ import annotations

import hashlib
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.infrastructure.runtime.blocking import run_blocking
from backend.modules.platform.identity.models import User
from backend.modules.vision.models.active_learning_service import (
    _scope_key,
    score_active_learning_run,
)
from backend.modules.vision.models.application_base import (
    VisionConflict,
    VisionNotFound,
    VisionValidationError,
)
from backend.modules.vision.models.drift_service import aggregate_model_drift
from backend.modules.vision.models.learning_models import ActiveLearningCandidate
from backend.modules.vision.models.learning_schemas import (
    ActiveLearningCandidateOut,
    CandidateDismissRequest,
    CandidateMaterializeOut,
    CandidateMaterializeRequest,
    ModelDriftFeedbackOut,
    ScoreRunOut,
)
from backend.modules.vision.models.models import (
    DatasetImage,
    DatasetVersion,
    VisionStorageObject,
)
from backend.modules.vision.models.repository import VisionRepository
from backend.modules.vision.models.service.dataset_service import prepare_uploaded_image


class LearningOperations:
    @staticmethod
    def _candidate_output(candidate: ActiveLearningCandidate) -> ActiveLearningCandidateOut:
        return ActiveLearningCandidateOut(
            id=candidate.id,
            source_observation_id=candidate.source_observation_id,
            source_evidence_id=candidate.source_evidence_id,
            source_run_id=candidate.source_run_id,
            model_version=candidate.model_version,
            observation_class=candidate.observation_class,
            field_id=candidate.field_id,
            score=candidate.score,
            reasons=candidate.reasons,
            evidence=candidate.evidence_snapshot,
            review_state=candidate.review_state,
            duplicate_count=candidate.duplicate_count,
            dismissal_reason=candidate.dismissal_reason,
            accepted_dataset_id=candidate.accepted_dataset_id,
            accepted_image_id=candidate.accepted_image_id,
            created_at=candidate.created_at,
            updated_at=candidate.updated_at,
        )

    async def score_active_learning_run(
        self, db: AsyncSession, run_id: str, user: User
    ) -> ScoreRunOut:
        scored, created, updated = await score_active_learning_run(db, run_id=run_id, user=user)
        if scored == 0:
            raise VisionNotFound("Agriculture analysis run not found or has no observations")
        return ScoreRunOut(source_run_id=run_id, scored=scored, created=created, updated=updated)

    async def list_active_learning_candidates(
        self,
        db: AsyncSession,
        user: User,
        *,
        review_state: str | None,
        reason: str | None,
        observation_class: str | None,
        model_version: str | None,
        field_id: int | None,
        created_from: datetime | None,
        created_to: datetime | None,
        offset: int,
        limit: int,
    ) -> tuple[list[ActiveLearningCandidateOut], int]:
        conditions = [ActiveLearningCandidate.scope_key == _scope_key(user)]
        if review_state:
            conditions.append(ActiveLearningCandidate.review_state == review_state)
        if reason:
            safe_reason = "".join(
                character for character in reason.lower() if character.isalnum() or character == "_"
            )
            if safe_reason != reason.lower() or not safe_reason:
                raise VisionValidationError("Active-learning reason filter is invalid")
            conditions.append(ActiveLearningCandidate.reason_codes.like(f"%|{safe_reason}|%"))
        if observation_class:
            conditions.append(ActiveLearningCandidate.observation_class == observation_class)
        if model_version:
            conditions.append(ActiveLearningCandidate.model_version == model_version)
        if field_id is not None:
            conditions.append(ActiveLearningCandidate.field_id == field_id)
        if created_from:
            conditions.append(ActiveLearningCandidate.created_at >= created_from)
        if created_to:
            conditions.append(ActiveLearningCandidate.created_at <= created_to)
        ordered = (
            select(ActiveLearningCandidate)
            .where(*conditions)
            .order_by(
                ActiveLearningCandidate.score.desc(), ActiveLearningCandidate.created_at.desc()
            )
        )
        total = int(
            await db.scalar(
                select(func.count()).select_from(ActiveLearningCandidate).where(*conditions)
            )
            or 0
        )
        rows = list((await db.scalars(ordered.offset(offset).limit(limit))).all())
        return [self._candidate_output(item) for item in rows], total

    async def dismiss_active_learning_candidates(
        self, db: AsyncSession, payload: CandidateDismissRequest, user: User
    ) -> list[ActiveLearningCandidateOut]:
        ids = list(dict.fromkeys(payload.candidate_ids))
        rows = list(
            (
                await db.scalars(
                    select(ActiveLearningCandidate)
                    .where(
                        ActiveLearningCandidate.id.in_(ids),
                        ActiveLearningCandidate.scope_key == _scope_key(user),
                    )
                    .with_for_update()
                )
            ).all()
        )
        if len(rows) != len(ids):
            raise VisionNotFound("One or more active-learning candidates were not found")
        now = datetime.now(UTC)
        for candidate in rows:
            if candidate.review_state != "pending":
                raise VisionConflict("Only pending candidates can be dismissed")
            candidate.review_state = "dismissed"
            candidate.dismissal_reason = payload.reason.strip()
            candidate.reviewed_by_user_id = user.id
            candidate.reviewed_at = now
        await db.commit()
        return [self._candidate_output(item) for item in rows]

    async def materialize_active_learning_candidates(
        self, db: AsyncSession, payload: CandidateMaterializeRequest, user: User
    ) -> CandidateMaterializeOut:
        project = await VisionRepository(db).get_project(payload.target_project_id, user)
        if project is None:
            raise VisionNotFound("Target vision project not found")
        dataset: DatasetVersion | None = None
        if payload.dataset_id:
            dataset = await VisionRepository(db).get_dataset(payload.dataset_id, user)
            if dataset is None or dataset.project_id != project.id:
                raise VisionNotFound("Target dataset not found")
            self._assert_mutable(dataset)  # type: ignore[attr-defined]
        else:
            created = await self.create_dataset(  # type: ignore[attr-defined]
                db,
                project.id,
                user,
                clone_from_dataset_id=payload.clone_from_dataset_id,
            )
            dataset = await VisionRepository(db).get_dataset(created.id, user)
        if dataset is None:
            raise VisionNotFound("Target dataset not found")
        ids = list(dict.fromkeys(payload.candidate_ids))
        candidates = list(
            (
                await db.scalars(
                    select(ActiveLearningCandidate)
                    .where(
                        ActiveLearningCandidate.id.in_(ids),
                        ActiveLearningCandidate.scope_key == _scope_key(user),
                    )
                    .with_for_update()
                )
            ).all()
        )
        if len(candidates) != len(ids):
            raise VisionNotFound("One or more active-learning candidates were not found")
        from backend.modules.vision.inference.application import (
            VideoAnalysisApplication,
            VideoAnalysisNotFound,
        )

        video = VideoAnalysisApplication()
        added = 0
        duplicates = 0
        accepted_ids: list[str] = []
        for candidate in candidates:
            if candidate.review_state != "pending":
                raise VisionConflict("Only pending candidates can be added to a dataset")
            detection_id = (candidate.evidence_snapshot or {}).get("detection_id")
            if not detection_id:
                raise VisionValidationError(
                    f"Candidate {candidate.id} has no retained image evidence"
                )
            try:
                path, media_type = await video.resolve_evidence_content_path(
                    db, detection_id=str(detection_id), user=user
                )
            except VideoAnalysisNotFound as exc:
                raise VisionValidationError(
                    f"Candidate {candidate.id} evidence is unavailable"
                ) from exc
            prepared = await run_blocking(
                prepare_uploaded_image,
                await run_blocking(
                    path.read_bytes,
                    boundary="filesystem",
                    operation="read_active_learning_evidence",
                    timeout_s=60,
                ),
                filename=path.name,
                content_type=media_type,
                project_id=project.id,
                dataset_version=dataset.version,
                storage=self.storage,  # type: ignore[attr-defined]
                boundary="cpu",
                operation="prepare_active_learning_evidence",
                timeout_s=120,
            )
            existing = await db.scalar(
                select(DatasetImage).where(
                    DatasetImage.dataset_id == dataset.id,
                    DatasetImage.sha256 == prepared.sha256,
                )
            )
            if existing is not None:
                image = existing
                duplicates += 1
                for uri in (prepared.storage_uri, prepared.thumbnail_uri):
                    await run_blocking(
                        self.storage.resolve_uri(uri).unlink,  # type: ignore[attr-defined]
                        missing_ok=True,
                        boundary="filesystem",
                        operation="remove_duplicate_active_learning_copy",
                        timeout_s=30,
                    )
            else:
                image = DatasetImage(
                    dataset_id=dataset.id,
                    storage_uri=prepared.storage_uri,
                    thumbnail_uri=prepared.thumbnail_uri,
                    source_type="active_learning",
                    source_group=f"production-run:{candidate.source_run_id}",
                    source_video_id=(candidate.evidence_snapshot or {}).get("source_video_id"),
                    field_id=candidate.field_id,
                    frame_index=(candidate.evidence_snapshot or {}).get("frame_index"),
                    timestamp_seconds=(candidate.evidence_snapshot or {}).get("timestamp_seconds"),
                    width=prepared.width,
                    height=prepared.height,
                    sha256=prepared.sha256,
                    perceptual_hash=prepared.perceptual_hash,
                    quality_score=prepared.quality_score,
                    selected=True,
                    annotation_status="unlabeled",
                    metadata_json={
                        **prepared.metadata,
                        "active_learning": {
                            "candidate_id": candidate.id,
                            "source_observation_id": candidate.source_observation_id,
                            "source_evidence_id": candidate.source_evidence_id,
                            "source_run_id": candidate.source_run_id,
                            "model_version": candidate.model_version,
                            "score": candidate.score,
                            "reasons": candidate.reasons,
                        },
                    },
                )
                db.add(image)
                await db.flush()
                for uri, kind in (
                    (prepared.storage_uri, "dataset_image"),
                    (prepared.thumbnail_uri, "dataset_thumbnail"),
                ):
                    stored_path = self.storage.resolve_uri(uri)  # type: ignore[attr-defined]
                    stored_checksum = await run_blocking(
                        lambda target: hashlib.sha256(target.read_bytes()).hexdigest(),
                        stored_path,
                        boundary="filesystem",
                        operation="checksum_active_learning_copy",
                        timeout_s=60,
                    )
                    storage_object = VisionStorageObject(
                        checksum=stored_checksum,
                        size=int(stored_path.stat().st_size),
                        mime="image/jpeg",
                        owner_type=kind,
                        owner_id=image.id,
                        state="final",
                        retention_policy="dataset_media",
                        backend_key=uri.removeprefix("vision://"),
                    )
                    db.add(storage_object)
                    await db.flush()
                    if kind == "dataset_image":
                        image.storage_object_id = storage_object.id
                    else:
                        image.thumbnail_storage_object_id = storage_object.id
                added += 1
            candidate.review_state = "accepted"
            candidate.accepted_dataset_id = dataset.id
            candidate.accepted_image_id = image.id
            candidate.reviewed_by_user_id = user.id
            candidate.reviewed_at = datetime.now(UTC)
            accepted_ids.append(candidate.id)
        await self._refresh_dataset(db, dataset)  # type: ignore[attr-defined]
        await db.commit()
        return CandidateMaterializeOut(
            dataset_id=dataset.id,
            dataset_version=dataset.version,
            added=added,
            duplicates=duplicates,
            candidate_ids=accepted_ids,
            labeling_url=(f"/dashboard/agriculture/vision-models/datasets/{dataset.id}/label"),
        )

    async def model_drift_feedback(
        self, db: AsyncSession, model_version: str, user: User
    ) -> ModelDriftFeedbackOut:
        drift = await aggregate_model_drift(db, model_version=model_version, user=user)
        total = drift.total
        candidate_count = int(
            await db.scalar(
                select(func.count())
                .select_from(ActiveLearningCandidate)
                .where(
                    ActiveLearningCandidate.scope_key == _scope_key(user),
                    or_(
                        ActiveLearningCandidate.model_version == model_version,
                        ActiveLearningCandidate.vision_model_version_id == model_version,
                    ),
                )
            )
            or 0
        )

        def rate(value: int) -> float | None:
            return round(min(value, total) / total, 6) if total else None

        def buckets(values: Mapping[str, int]) -> list[dict[str, Any]]:
            return [{"label": label, "count": count} for label, count in sorted(values.items())]

        return ModelDriftFeedbackOut(
            model_version=model_version,
            observation_count=total,
            confirmation_rate=rate(drift.states["confirmed"]),
            rejection_rate=rate(drift.states["rejected"]),
            relabel_rate=rate(drift.states["relabelled"]),
            active_learning_candidate_rate=rate(candidate_count),
            confidence_distribution=buckets(drift.confidence),
            class_distribution=buckets(drift.classes),
            field_distribution=buckets(drift.fields),
            crop_distribution=buckets(drift.crops),
            environment_distribution=buckets(drift.environments),
        )
