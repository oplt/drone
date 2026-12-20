# mypy: disable-error-code=untyped-decorator
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database.session import get_db
from backend.modules.platform.identity.dependencies import OrgUser, require_org_user
from backend.modules.vision.models.api_dependencies import application, http_error
from backend.modules.vision.models.application import VisionConflict, VisionNotFound
from backend.modules.vision.models.learning_schemas import (
    ReleaseGateOut,
    ReleaseReviewRequest,
    TrainingMetricSeriesOut,
)

router = APIRouter()


@router.get("/training-runs/{run_id}/metrics", response_model=TrainingMetricSeriesOut)
async def get_training_metrics(
    run_id: str,
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_user),
) -> TrainingMetricSeriesOut:
    try:
        return await application.get_training_metric_series(db, run_id, org_user.user)
    except VisionNotFound as exc:
        raise http_error(exc) from exc


@router.get("/model-versions/{version_id}/release-gate", response_model=ReleaseGateOut)
async def get_release_gate(
    version_id: str,
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_user),
) -> ReleaseGateOut:
    try:
        return await application.get_model_release_gate(db, version_id, org_user.user)
    except VisionNotFound as exc:
        raise http_error(exc) from exc


@router.put("/model-versions/{version_id}/release-review", response_model=ReleaseGateOut)
async def review_release(
    version_id: str,
    payload: ReleaseReviewRequest,
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_user),
) -> ReleaseGateOut:
    try:
        return await application.review_model_release(db, version_id, payload, org_user.user)
    except (VisionConflict, VisionNotFound) as exc:
        raise http_error(exc) from exc
