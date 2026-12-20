"""Bridge confirmed agriculture review corrections into the labeling queue."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.governance.audit_service import record_operational_audit
from backend.modules.platform.identity.models import User
from backend.modules.vision.models.active_learning_service import (
    score_active_learning_observation,
)

_REVIEW_STATES_FOR_LEARNING = frozenset({"confirmed", "rejected", "relabelled"})


async def enqueue_review_for_active_learning(
    db: AsyncSession,
    *,
    observation_id: str,
    user: User,
    review_state: str | None = None,
) -> bool:
    if review_state is not None and review_state not in _REVIEW_STATES_FOR_LEARNING:
        return False
    scored = await score_active_learning_observation(
        db,
        observation_id=observation_id,
        user=user,
    )
    if scored is None:
        return False
    candidate, created = scored
    record_operational_audit(
        db,
        org_id=user.org_id,
        actor_user_id=user.id,
        action="active_learning.candidate_scored",
        resource_type="active_learning_candidate",
        resource_id=candidate.id,
        source="agriculture_review",
        metadata={
            "observation_id": observation_id,
            "review_state": review_state,
            "created": created,
            "dedupe_fingerprint": candidate.dedupe_fingerprint,
            "score": candidate.score,
        },
    )
    return True
