"""Recover vision training runs whose worker leases expired."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select

from backend.core.database.session import Session
from backend.modules.vision.models.lifecycle import append_training_status_event
from backend.modules.vision.models.models import TrainingRun


async def reconcile_stale_training_runs(*, limit: int = 100) -> int:
    now = datetime.now(UTC)
    async with Session() as db:
        runs = list(
            (
                await db.scalars(
                    select(TrainingRun)
                    .where(
                        TrainingRun.status.in_(("running", "cancelling")),
                        TrainingRun.lease_expires_at.is_not(None),
                        TrainingRun.lease_expires_at <= now,
                    )
                    .order_by(TrainingRun.lease_expires_at)
                    .with_for_update(skip_locked=True)
                    .limit(max(1, min(limit, 500)))
                )
            ).all()
        )
        for run in runs:
            run.status = "failed"
            run.error = "Training worker heartbeat expired. Start a new training run."
            run.finished_at = now
            run.lease_owner = None
            run.heartbeat_at = None
            run.lease_expires_at = None
            run.terminal_reason_code = "WORKER_LEASE_EXPIRED"
            run.terminal_stage = "worker_lease"
            await append_training_status_event(
                db,
                run,
                "training.failed",
                f"lease-expired:a{run.attempt}",
                {
                    "error": run.error,
                    "terminal_reason_code": run.terminal_reason_code,
                },
            )
        if runs:
            await db.commit()
        else:
            await db.rollback()
        return len(runs)
