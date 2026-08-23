from unittest.mock import AsyncMock, patch

import pytest

from backend.modules.agriculture.active_learning_bridge import (
    enqueue_review_for_active_learning,
)


@pytest.mark.asyncio
async def test_enqueue_review_for_active_learning_delegates_to_scoring() -> None:
    from types import SimpleNamespace

    user = SimpleNamespace(id=1, org_id=10)
    candidate = SimpleNamespace(id="candidate-1", dedupe_fingerprint="fp-1", score=0.8)
    with patch(
        "backend.modules.agriculture.active_learning_bridge.score_active_learning_observation",
        new=AsyncMock(return_value=(candidate, True)),
    ), patch(
        "backend.modules.agriculture.active_learning_bridge.record_operational_audit",
    ):
        queued = await enqueue_review_for_active_learning(
            AsyncMock(),
            observation_id="obs-1",
            user=user,
            review_state="confirmed",
        )
    assert queued is True


@pytest.mark.asyncio
async def test_enqueue_review_skips_unreviewed_states() -> None:
    from types import SimpleNamespace

    user = SimpleNamespace(id=1, org_id=10)
    with patch(
        "backend.modules.agriculture.active_learning_bridge.score_active_learning_observation",
        new=AsyncMock(),
    ) as score:
        queued = await enqueue_review_for_active_learning(
            AsyncMock(),
            observation_id="obs-1",
            user=user,
            review_state="unreviewed",
        )
    score.assert_not_called()
    assert queued is False
