from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.compute.quota_service import get_quota
from backend.modules.platform.identity.models import User
from backend.modules.vision.models.application_base import VisionConflict
from backend.modules.vision.models.config import vision_settings
from backend.modules.vision.models.models import TrainingRun, VisionProject
from backend.modules.vision.models.repository import VisionRepository


async def assert_training_submission_quota(
    db: AsyncSession, *, user: User, org_id: int | None
) -> None:
    active = await db.scalar(
        select(func.count())
        .select_from(TrainingRun)
        .join(VisionProject)
        .where(
            VisionRepository.project_visible_to(user),
            TrainingRun.status.in_(("queued", "running", "cancelling")),
        )
    )
    limit = vision_settings.vision_max_active_training_runs_per_org
    if org_id is not None:
        limit = (await get_quota(db, org_id)).concurrent_training_jobs
    if int(active or 0) >= limit:
        raise VisionConflict(
            "Organization concurrent training quota reached; retry after an active run finishes"
        )
