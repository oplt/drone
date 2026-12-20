from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.platform.identity.dependencies import ORG_WRITE_ROLES
from backend.modules.platform.identity.models import User
from backend.modules.vision.models.application_base import VisionConflict, VisionNotFound
from backend.modules.vision.models.config import vision_settings
from backend.modules.vision.models.learning_models import VisionModelReleaseReview
from backend.modules.vision.models.learning_schemas import (
    ReleaseGateCheck,
    ReleaseGateOut,
    ReleaseReviewRequest,
)
from backend.modules.vision.models.models import DatasetVersion, ModelVersion
from backend.modules.vision.models.release_policy import evaluate_release
from backend.modules.vision.models.repository import VisionRepository


class GovernanceOperations:
    async def review_model_release(
        self,
        db: AsyncSession,
        version_id: str,
        payload: ReleaseReviewRequest,
        user: User,
    ) -> ReleaseGateOut:
        if getattr(user, "role", None) not in ORG_WRITE_ROLES:
            raise VisionConflict("Release review requires an authorized organization role")
        version = await VisionRepository(db).get_model_version(version_id, user)
        if version is None:
            raise VisionNotFound("Model version not found")
        review = await db.scalar(
            select(VisionModelReleaseReview).where(
                VisionModelReleaseReview.model_version_id == version.id
            )
        )
        if review is None:
            review = VisionModelReleaseReview(model_version_id=version.id)
            db.add(review)
        review.approved = payload.approved
        review.leakage_reviewed = payload.leakage_reviewed
        review.note = payload.note.strip()
        review.reviewed_by_user_id = user.id
        review.reviewed_at = datetime.now(UTC)
        await db.commit()
        return await self.get_model_release_gate(db, version_id, user)

    async def get_model_release_gate(
        self, db: AsyncSession, version_id: str, user: User
    ) -> ReleaseGateOut:
        repo = VisionRepository(db)
        version = await repo.get_model_version(version_id, user)
        if version is None:
            raise VisionNotFound("Model version not found")
        dataset = await db.get(DatasetVersion, version.dataset_id)
        review = await db.scalar(
            select(VisionModelReleaseReview).where(
                VisionModelReleaseReview.model_version_id == version.id
            )
        )
        production = await db.scalar(
            select(ModelVersion).where(
                ModelVersion.model_id == version.model_id,
                ModelVersion.status == "production",
                ModelVersion.id != version.id,
            )
        )
        production_summary = production.metrics.get("summary", {}) if production else {}
        production_map50 = production_summary.get("map50")
        leakage_unresolved = bool(
            dataset is None
            or (dataset.curation_summary or {}).get("split_leakage_risk")
            or (dataset.curation_summary or {}).get("quality_flags", {}).get("split_leakage_risk")
        )
        artifact_verified = await self._verify_weights_checksum(  # type: ignore[attr-defined]
            version.weights_uri, version.checksum
        )
        policy = evaluate_release(
            status=version.status,
            metrics=version.metrics,
            weights_uri=version.weights_uri,
            checksum=version.checksum,
            capability_id=version.model.project.capability_id,
            minimum_map50=vision_settings.vision_release_min_map50,
            training_run_id=version.training_run_id,
            dataset_id=version.dataset_id,
            dataset_version=dataset.version if dataset else None,
            dataset_manifest_checksum=dataset.manifest_checksum if dataset else None,
            test_count=dataset.test_count if dataset else 0,
            artifact_verified=artifact_verified,
            production_map50=(
                float(production_map50) if isinstance(production_map50, (int, float)) else None
            ),
            max_map50_regression=vision_settings.vision_max_map50_regression,
            task_type=version.model.task_type,
            classes=version.classes,
            reviewer_approved=bool(review and review.approved),
            leakage_unresolved=leakage_unresolved,
        )
        failed = set(policy.reasons)
        definitions = (
            ("candidate", "model version must be a candidate"),
            ("artifact_checksum", "model artifact weights and checksum are required"),
            ("artifact_verified", "model artifact checksum could not be verified against file"),
            ("training_lineage", "training run lineage is required"),
            ("dataset_lineage", "dataset lineage is required"),
            ("evaluation_dataset", "evaluation test set must be non-empty"),
            ("reviewer_approval", "reviewer approval is required"),
            ("split_leakage", "dataset split leakage must be resolved"),
        )
        checks = [
            ReleaseGateCheck(
                code=code,
                passed=message not in failed,
                explanation=(
                    f"Passed: {message.removesuffix('.')}" if message not in failed else message
                ),
            )
            for code, message in definitions
        ]
        defined_messages = {message for _, message in definitions}
        checks.extend(
            ReleaseGateCheck(code=f"policy_{index + 1}", passed=False, explanation=reason)
            for index, reason in enumerate(policy.reasons)
            if reason not in defined_messages
        )
        return ReleaseGateOut(
            model_version_id=version.id,
            eligible=policy.eligible,
            policy_version=policy.policy_version,
            checks=checks,
            failed_reasons=list(policy.reasons),
            reviewer=(
                {
                    "approved": review.approved,
                    "leakage_reviewed": review.leakage_reviewed,
                    "note": review.note,
                    "reviewed_by_user_id": review.reviewed_by_user_id,
                    "reviewed_at": review.reviewed_at,
                }
                if review
                else None
            ),
            production_model_version_id=production.id if production else None,
        )
