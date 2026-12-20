from __future__ import annotations

from backend.core.retry import retry_delay_seconds
from backend.entrypoints.workers.async_loop import WorkerLoopState
from backend.entrypoints.workers.celery_app import celery_app
from backend.modules.vision.models.prelabel_service import fail_prelabel_job, run_prelabel_job

_worker_loop = WorkerLoopState()


@celery_app.task(
    bind=True,
    max_retries=2,
    name="vision_models.prelabel_image",
    time_limit=1200,
    soft_time_limit=1080,
)
def prelabel_vision_image(self, job_id: str):
    try:
        return _worker_loop.run(run_prelabel_job(job_id))
    except Exception as exc:
        if self.request.retries >= self.max_retries:
            _worker_loop.run(fail_prelabel_job(job_id, str(exc)))
            raise
        raise self.retry(
            exc=exc,
            countdown=retry_delay_seconds(attempt=self.request.retries, max_seconds=300),
        ) from exc
