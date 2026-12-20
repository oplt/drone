# mypy: disable-error-code=untyped-decorator
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database.session import get_db
from backend.modules.platform.identity.dependencies import OrgUser, require_org_user
from backend.modules.vision.models.api_dependencies import application, http_error
from backend.modules.vision.models.application import (
    VisionConflict,
    VisionNotFound,
    VisionValidationError,
)
from backend.modules.vision.models.learning_schemas import (
    ActiveLearningCandidateOut,
    ActiveLearningCandidatePage,
    CandidateDismissRequest,
    CandidateMaterializeOut,
    CandidateMaterializeRequest,
    ModelDriftFeedbackOut,
    ScoreRunOut,
)

router = APIRouter(prefix="/active-learning")


@router.post("/runs/{run_id}/score", response_model=ScoreRunOut)
async def score_run(
    run_id: str,
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_user),
) -> ScoreRunOut:
    try:
        return await application.score_active_learning_run(db, run_id, org_user.user)
    except VisionNotFound as exc:
        raise http_error(exc) from exc


@router.get("/candidates", response_model=ActiveLearningCandidatePage)
async def list_candidates(
    review_state: Literal["pending", "accepted", "dismissed"] | None = Query(default="pending"),
    reason: str | None = None,
    observation_class: str | None = None,
    model_version: str | None = None,
    field_id: int | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_user),
) -> ActiveLearningCandidatePage:
    try:
        items, total = await application.list_active_learning_candidates(
            db,
            org_user.user,
            review_state=review_state,
            reason=reason,
            observation_class=observation_class,
            model_version=model_version,
            field_id=field_id,
            created_from=created_from,
            created_to=created_to,
            offset=offset,
            limit=limit,
        )
    except VisionValidationError as exc:
        raise http_error(exc) from exc
    return ActiveLearningCandidatePage(items=items, total=total, offset=offset, limit=limit)


@router.post("/candidates/dismiss", response_model=list[ActiveLearningCandidateOut])
async def dismiss_candidates(
    payload: CandidateDismissRequest,
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_user),
) -> list[ActiveLearningCandidateOut]:
    try:
        result: list[
            ActiveLearningCandidateOut
        ] = await application.dismiss_active_learning_candidates(db, payload, org_user.user)
        return result
    except (VisionConflict, VisionNotFound) as exc:
        raise http_error(exc) from exc


@router.post("/candidates/materialize", response_model=CandidateMaterializeOut)
async def materialize_candidates(
    payload: CandidateMaterializeRequest,
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_user),
) -> CandidateMaterializeOut:
    try:
        return await application.materialize_active_learning_candidates(db, payload, org_user.user)
    except (VisionConflict, VisionNotFound, VisionValidationError) as exc:
        raise http_error(exc) from exc


@router.get("/models/{model_version}/drift", response_model=ModelDriftFeedbackOut)
async def model_drift(
    model_version: str,
    db: AsyncSession = Depends(get_db),
    org_user: OrgUser = Depends(require_org_user),
) -> ModelDriftFeedbackOut:
    return await application.model_drift_feedback(db, model_version, org_user.user)
