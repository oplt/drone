"""Agriculture analysis orchestration facade and inference wait-state machine."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config.runtime import settings
from backend.modules.agriculture.analysis_readiness import (
    AgricultureAnalysisReadinessError,
    compute_analysis_readiness,
    resolve_analysis_request,
)
from backend.modules.agriculture.analysis_stages import video_inference_stage
from backend.modules.agriculture.analysis_video_jobs import ensure_analysis_video_jobs
from backend.modules.agriculture.models import (
    AgricultureAnalysisRun,
    AgricultureAnalysisStage,
    AgricultureAnalysisVideoJob,
    AgricultureFlight,
)
from backend.modules.platform.identity.models import User
from backend.modules.vision.inference.contracts import video_analysis_port

__all__ = [
    "AgricultureAnalysisOrchestration",
    "AgricultureAnalysisReadinessError",
    "agriculture_analysis_orchestration",
]


class AgricultureAnalysisOrchestration:
    async def readiness(
        self,
        db: AsyncSession,
        *,
        flight: AgricultureFlight,
        user: User,
    ) -> dict[str, Any]:
        return await compute_analysis_readiness(db, flight=flight, user=user)

    async def resolve_request(
        self,
        db: AsyncSession,
        *,
        flight: AgricultureFlight,
        user: User,
        requested: list[object],
    ) -> tuple[list[str], dict[str, dict[str, Any]], dict[str, Any]]:
        return await resolve_analysis_request(
            db,
            flight=flight,
            user=user,
            requested=requested,
            readiness=self.readiness,
        )

    async def ensure_video_jobs(
        self,
        db: AsyncSession,
        *,
        run: AgricultureAnalysisRun,
        flight: AgricultureFlight,
        user: User,
        force: bool = False,
    ) -> list[AgricultureAnalysisVideoJob]:
        return await ensure_analysis_video_jobs(
            db,
            run=run,
            flight=flight,
            user=user,
            force=force,
            video_stage=self._video_stage,
        )

    async def ensure_run_video_jobs(
        self,
        db: AsyncSession,
        *,
        run: AgricultureAnalysisRun,
        flight: AgricultureFlight,
        force: bool | None = None,
    ) -> list[AgricultureAnalysisVideoJob]:
        if force is None:
            force = bool((run.counters or {}).get("resubmit_video_jobs"))
        user = (
            await db.get(User, run.requested_by_user_id)
            if run.requested_by_user_id
            else None
        )
        if user is None:
            raise RuntimeError("Required video inference could not be submitted.")
        links = await self.ensure_video_jobs(
            db, run=run, flight=flight, user=user, force=force
        )
        if force:
            run.counters = {**(run.counters or {}), "resubmit_video_jobs": False}
        return links

    async def prerequisite_state(
        self,
        db: AsyncSession,
        *,
        run: AgricultureAnalysisRun,
        flight: AgricultureFlight,
    ) -> tuple[str, list[str]]:
        links = list(
            (
                await db.scalars(
                    select(AgricultureAnalysisVideoJob).where(
                        AgricultureAnalysisVideoJob.run_id == run.id
                    )
                )
            ).all()
        )
        if not run.model_versions:
            return "completed", []
        if not links:
            stage = await self._video_stage(db, run.id)
            stage.status = "failed"
            stage.finished_at = datetime.now(UTC)
            stage.error = "Required video inference jobs were not linked to this run."
            run.status = "failed"
            run.error = stage.error
            run.finished_at = stage.finished_at
            await db.commit()
            return "failed", []
        job_ids = sorted({item.video_job_id for item in links})
        jobs = await video_analysis_port.list_jobs(
            db,
            job_ids=job_ids,
            org_id=flight.org_id,
            user_id=run.requested_by_user_id,
        )
        by_id = {job.id: job for job in jobs}
        stage = await self._video_stage(db, run.id)
        missing = sorted(set(job_ids) - set(by_id))
        failed = [job for job in jobs if job.status in {"failed", "cancelled"}]
        completed = [job for job in jobs if job.status == "completed"]
        if missing or failed:
            stage.status = "failed"
            stage.finished_at = datetime.now(UTC)
            stage.error = "Required video inference failed or became unavailable."
            stage.metrics = {
                "job_count": len(job_ids),
                "failed_job_ids": [job.id for job in failed],
                "missing_job_ids": missing,
                "terminal_reasons": {
                    job.id: job.terminal_reason_code for job in failed
                },
            }
            run.status = "failed"
            run.error = stage.error
            run.finished_at = datetime.now(UTC)
            await db.commit()
            return "failed", job_ids
        if len(completed) != len(job_ids):
            now = datetime.now(UTC)
            wait_started_raw = (run.audit_json or {}).get("inference_wait_started_at")
            if wait_started_raw:
                wait_started = datetime.fromisoformat(str(wait_started_raw))
                if wait_started.tzinfo is None:
                    wait_started = wait_started.replace(tzinfo=UTC)
            else:
                wait_started = now
                run.audit_json = {
                    **(run.audit_json or {}),
                    "inference_wait_started_at": now.isoformat(),
                }
            timeout_s = settings.agriculture_inference_wait_timeout_seconds
            if now - wait_started >= timedelta(seconds=timeout_s):
                stage.status = "failed"
                stage.finished_at = now
                stage.error = (
                    "Required video inference exceeded the allowed wait time."
                )
                stage.metrics = {
                    "job_count": len(job_ids),
                    "completed_job_count": len(completed),
                    "job_statuses": {job.id: job.status for job in jobs},
                    "wait_started_at": wait_started.isoformat(),
                    "terminal_reason_code": "VIDEO_INFERENCE_WAIT_TIMEOUT",
                }
                run.status = "failed"
                run.error = stage.error
                run.finished_at = now
                await db.commit()
                return "failed", job_ids
            stage.status = "running"
            stage.started_at = stage.started_at or now
            stage.progress = (
                len(completed) / len(job_ids) * 100.0 if job_ids else 100.0
            )
            stage.metrics = {
                "job_count": len(job_ids),
                "completed_job_count": len(completed),
                "job_statuses": {job.id: job.status for job in jobs},
                "wait_started_at": wait_started.isoformat(),
            }
            run.status = "waiting_inference"
            run.progress = max(run.progress, 10.0)
            await db.commit()
            return "waiting", job_ids

        stage.status = "completed"
        stage.progress = 100.0
        stage.finished_at = datetime.now(UTC)
        stage.error = None
        stage.metrics = {
            "job_count": len(job_ids),
            "completed_job_count": len(completed),
            "source_checksums": {job.id: job.source_checksum for job in completed},
            "model_versions": {job.id: job.model_version for job in completed},
        }
        for link in links:
            job = by_id[link.video_job_id]
            link.inference_snapshot = {
                **(link.inference_snapshot or {}),
                "source_checksum": job.source_checksum,
                "resolved_model_version": job.model_version,
                "completed_at": datetime.now(UTC).isoformat(),
            }
        await db.commit()
        return "completed", job_ids

    @staticmethod
    async def _video_stage(
        db: AsyncSession, run_id: str
    ) -> AgricultureAnalysisStage:
        return await video_inference_stage(db, run_id)


agriculture_analysis_orchestration = AgricultureAnalysisOrchestration()
