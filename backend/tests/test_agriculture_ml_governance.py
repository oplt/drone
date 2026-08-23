from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from backend.modules.agriculture.governance import ASSISTANT_EXECUTION_MODE
from backend.modules.agriculture.recommendation_service import (
    VerifiedAgricultureRecommendationService,
)


def test_assistant_is_advisory_only():
    assert ASSISTANT_EXECUTION_MODE == "advisory_only"


@pytest.mark.asyncio
async def test_recommendations_require_verified_findings_before_governed_action():
    from fastapi import HTTPException

    service = VerifiedAgricultureRecommendationService()
    org_user = SimpleNamespace(org_id=1, user=SimpleNamespace(id=9))

    class ScalarResult:
        def all(self):
            return [
                SimpleNamespace(
                    id="obs-1",
                    review_state="unreviewed",
                    run_id="run-1",
                    field_id=1,
                    flight_id="flight-1",
                    observation_type="weed",
                )
            ]

    db = SimpleNamespace(scalars=AsyncMock(return_value=ScalarResult()))
    with pytest.raises(HTTPException) as exc:
        await service.create(
            db,
            org_user=org_user,
            finding_ids=["obs-1"],
            recommendation_kind="inspect",
            rationale="Check north edge",
        )
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_active_learning_bridge_records_operational_audit():
    from backend.modules.agriculture.active_learning_bridge import (
        enqueue_review_for_active_learning,
    )

    user = SimpleNamespace(id=1, org_id=10)
    candidate = SimpleNamespace(
        id="candidate-1",
        dedupe_fingerprint="fp-1",
        score=0.8,
    )
    with patch(
        "backend.modules.agriculture.active_learning_bridge.score_active_learning_observation",
        new=AsyncMock(return_value=(candidate, True)),
    ), patch(
        "backend.modules.agriculture.active_learning_bridge.record_operational_audit",
    ) as audit:
        queued = await enqueue_review_for_active_learning(
            AsyncMock(),
            observation_id="obs-1",
            user=user,
            review_state="confirmed",
        )
    assert queued is True
    audit.assert_called_once()
    assert audit.call_args.kwargs["metadata"]["observation_id"] == "obs-1"
