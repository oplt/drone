from __future__ import annotations

import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.vision_models.learning_models import TrainingEpochMetric

METRIC_ALIASES: dict[str, tuple[str, ...]] = {
    "train_loss": ("train/loss", "train/box_loss", "box_loss"),
    "val_loss": ("val/loss", "val/box_loss"),
    "precision": ("precision", "metrics/precision(B)"),
    "recall": ("recall", "metrics/recall(B)"),
    "map50": ("map50", "metrics/mAP50(B)"),
    "map50_95": ("map50_95", "metrics/mAP50-95(B)"),
    "epoch_duration_seconds": ("epoch_duration_seconds", "time"),
    "learning_rate": ("learning_rate", "lr", "lr/pg0"),
    "gpu_utilization": ("gpu_utilization",),
    "gpu_memory_mb": ("gpu_memory_mb",),
}


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def normalize_epoch_metrics(metrics: dict[str, Any]) -> dict[str, float | None]:
    normalized: dict[str, float | None] = {}
    for field, aliases in METRIC_ALIASES.items():
        normalized[field] = next(
            (value for key in aliases if (value := _number(metrics.get(key))) is not None),
            None,
        )
    return normalized


async def persist_epoch_metrics(
    db: AsyncSession,
    *,
    run_id: str,
    attempt: int,
    epoch: int,
    metrics: dict[str, float],
) -> None:
    normalized = normalize_epoch_metrics(metrics)
    record = await db.scalar(
        select(TrainingEpochMetric).where(
            TrainingEpochMetric.training_run_id == run_id,
            TrainingEpochMetric.attempt == attempt,
            TrainingEpochMetric.epoch == epoch,
        )
    )
    if record is None:
        record = TrainingEpochMetric(training_run_id=run_id, attempt=attempt, epoch=epoch)
        db.add(record)
    for field, value in normalized.items():
        setattr(record, field, value)
    record.raw_metrics = dict(metrics)
