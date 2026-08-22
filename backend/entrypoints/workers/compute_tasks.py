from __future__ import annotations

import socket
from typing import cast

from backend.core.database.session import Session
from backend.entrypoints.workers.async_loop import WorkerLoopState
from backend.entrypoints.workers.celery_app import celery_app
from backend.modules.compute.inventory_service import refresh_compute_metrics
from backend.modules.compute.scheduler_service import reconcile_compute_state
from backend.modules.compute.worker_runtime import register_local_gpus

_worker_loop = WorkerLoopState()


async def _heartbeat_and_reconcile() -> dict[str, int]:
    node = socket.gethostname()
    discovered = await register_local_gpus(node, node)
    async with Session() as db:
        result = await reconcile_compute_state(db)
        await refresh_compute_metrics(db)
        await db.commit()
    return {**result, "discovered_resources": discovered}


@celery_app.task(  # type: ignore[untyped-decorator]
    name="compute.heartbeat_and_reconcile", queue="scheduling"
)
def heartbeat_and_reconcile_compute() -> dict[str, int]:
    return cast(dict[str, int], _worker_loop.run(_heartbeat_and_reconcile()))
