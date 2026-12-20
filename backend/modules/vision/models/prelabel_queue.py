from __future__ import annotations

from backend.core.config.runtime import settings
from backend.modules.platform.jobs import enqueue_task
from backend.modules.platform.jobs.celery_queue import QueueEnqueueError


class VisionPrelabelQueueError(RuntimeError):
    pass


class VisionPrelabelQueue:
    def enqueue(self, job_id: str) -> str:
        try:
            return enqueue_task(
                "vision_models.prelabel_image",
                queue=settings.celery_video_analysis_queue,
                job_id=job_id,
            )
        except QueueEnqueueError as exc:
            raise VisionPrelabelQueueError("Model-assisted labeling worker is unavailable") from exc


vision_prelabel_queue = VisionPrelabelQueue()
