"""Shared analysis-stage persistence helpers."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.agriculture.models import AgricultureAnalysisStage


async def video_inference_stage(
    db: AsyncSession, run_id: str
) -> AgricultureAnalysisStage:
    stage = await db.scalar(
        select(AgricultureAnalysisStage).where(
            AgricultureAnalysisStage.run_id == run_id,
            AgricultureAnalysisStage.stage_name == "video_inference",
        )
    )
    if stage is None:
        stage = AgricultureAnalysisStage(
            run_id=run_id, stage_name="video_inference"
        )
        db.add(stage)
        await db.flush()
    return stage
