from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.platform.identity.models import User
from backend.modules.vision.models.application_base import VisionNotFound
from backend.modules.vision.models.learning_models import TrainingEpochMetric
from backend.modules.vision.models.learning_schemas import (
    TrainingEpochMetricOut,
    TrainingMetricSeriesOut,
)
from backend.modules.vision.models.repository import VisionRepository


class TrainingMetricOperations:
    async def get_training_metric_series(
        self, db: AsyncSession, run_id: str, user: User
    ) -> TrainingMetricSeriesOut:
        if await VisionRepository(db).get_training_run(run_id, user) is None:
            raise VisionNotFound("Training run not found")
        rows = list(
            (
                await db.scalars(
                    select(TrainingEpochMetric)
                    .where(TrainingEpochMetric.training_run_id == run_id)
                    .order_by(TrainingEpochMetric.attempt, TrainingEpochMetric.epoch)
                )
            ).all()
        )
        return TrainingMetricSeriesOut(
            run_id=run_id,
            series=[
                TrainingEpochMetricOut(
                    attempt=row.attempt,
                    epoch=row.epoch,
                    train_loss=row.train_loss,
                    val_loss=row.val_loss,
                    precision=row.precision,
                    recall=row.recall,
                    map50=row.map50,
                    map50_95=row.map50_95,
                    epoch_duration_seconds=row.epoch_duration_seconds,
                    learning_rate=row.learning_rate,
                    gpu_utilization=row.gpu_utilization,
                    gpu_memory_mb=row.gpu_memory_mb,
                    recorded_at=row.recorded_at,
                )
                for row in rows
            ],
        )
