from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.vision_models.learning_models import VisionModelReleaseReview
from backend.modules.vision_models.models import DatasetVersion, ModelVersion


async def release_review_context(
    db: AsyncSession,
    *,
    version: ModelVersion,
    dataset: DatasetVersion | None,
) -> tuple[VisionModelReleaseReview | None, bool]:
    review = await db.scalar(
        select(VisionModelReleaseReview).where(
            VisionModelReleaseReview.model_version_id == version.id
        )
    )
    summary = getattr(dataset, "curation_summary", None) or {}
    leakage = bool(
        dataset is None
        or summary.get("split_leakage_risk")
        or summary.get("quality_flags", {}).get("split_leakage_risk")
    )
    return review, leakage


def release_review_audit(review: VisionModelReleaseReview | None) -> dict[str, Any]:
    return {
        "review_id": review.id if review else None,
        "reviewed_by_user_id": review.reviewed_by_user_id if review else None,
        "note": review.note if review else None,
    }
