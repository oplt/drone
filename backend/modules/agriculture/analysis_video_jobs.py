"""Video-job linking and completed-inference fingerprint reuse."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Awaitable, Callable

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.agriculture.inference_profiles import video_request_for_profile
from backend.modules.agriculture.models import (
    AgricultureAnalysisRun,
    AgricultureAnalysisStage,
    AgricultureAnalysisVideoJob,
    AgricultureFlight,
)
from backend.modules.platform.identity.models import User
from backend.modules.vision.inference.contracts import VideoJobRef, video_analysis_port

VideoStageFn = Callable[[AsyncSession, str], Awaitable[AgricultureAnalysisStage]]


async def ensure_analysis_video_jobs(
    db: AsyncSession,
    *,
    run: AgricultureAnalysisRun,
    flight: AgricultureFlight,
    user: User,
    force: bool = False,
    video_stage: VideoStageFn,
) -> list[AgricultureAnalysisVideoJob]:
    model_snapshots = dict(run.model_versions or {})
    if not model_snapshots:
        return []
    sources = await video_analysis_port.list_mission_sources(
        db,
        mission_id=flight.mission_id,
        org_id=flight.org_id,
        user_id=user.id,
    )
    existing = list(
        (
            await db.scalars(
                select(AgricultureAnalysisVideoJob).where(
                    AgricultureAnalysisVideoJob.run_id == run.id
                )
            )
        ).all()
    )
    if force and existing:
        await video_analysis_port.cancel_jobs(
            db,
            job_ids=[item.video_job_id for item in existing],
            user=user,
        )
        await db.execute(
            delete(AgricultureAnalysisVideoJob).where(
                AgricultureAnalysisVideoJob.run_id == run.id
            )
        )
        await db.flush()
        existing = []
    existing_by_key = {(item.capability_id, item.video_id): item for item in existing}
    reusable_by_key: dict[
        tuple[str, str], tuple[VideoJobRef, AgricultureAnalysisVideoJob]
    ] = {}
    if not force and sources and model_snapshots:
        release_ids = {
            str(snapshot["release_id"]) for snapshot in model_snapshots.values()
        }
        candidates = list(
            (
                await db.scalars(
                    select(AgricultureAnalysisVideoJob)
                    .where(
                        AgricultureAnalysisVideoJob.run_id != run.id,
                        AgricultureAnalysisVideoJob.video_id.in_(
                            [source.id for source in sources]
                        ),
                        AgricultureAnalysisVideoJob.capability_id.in_(
                            list(model_snapshots)
                        ),
                        AgricultureAnalysisVideoJob.capability_release_id.in_(
                            release_ids
                        ),
                    )
                    .order_by(AgricultureAnalysisVideoJob.created_at.desc())
                    .limit(500)
                )
            ).all()
        )
        candidate_jobs = await video_analysis_port.list_jobs(
            db,
            job_ids=sorted({item.video_job_id for item in candidates}),
            org_id=flight.org_id,
            user_id=user.id,
        )
        jobs_by_id = {job.id: job for job in candidate_jobs}
        for candidate in candidates:
            key = (candidate.capability_id, candidate.video_id)
            if key in reusable_by_key:
                continue
            expected = dict(model_snapshots[candidate.capability_id])
            frozen = dict(candidate.inference_snapshot or {})
            job = jobs_by_id.get(candidate.video_job_id)
            expected_model = (
                f"registered:{expected['vision_model_version_id']}:"
                f"{expected['model_checksum']}"
            )
            if (
                job is not None
                and job.status == "completed"
                and bool(job.source_checksum)
                and job.source_checksum == frozen.get("source_checksum")
                and job.model_version_id == expected["vision_model_version_id"]
                and job.model_version == expected_model
                and frozen.get("vision_model_version_id")
                == expected["vision_model_version_id"]
                and frozen.get("model_checksum") == expected["model_checksum"]
                and dict(job.inference_profile or {})
                == expected.get("inference_profile", {})
                and frozen.get("inference_profile", {})
                == expected.get("inference_profile", {})
                and frozen.get("telemetry_match_version") == "nearest-telemetry.v1"
                and frozen.get("capability_contract_version")
                == "agriculture-capabilities.v1"
            ):
                reusable_by_key[key] = (job, candidate)
    for capability_id, snapshot in model_snapshots.items():
        profile = dict(snapshot.get("inference_profile") or {})
        request = video_request_for_profile(
            capability_id=capability_id,
            model_version_id=snapshot["vision_model_version_id"],
            profile=profile,
        )
        assert request.inference_profile is not None
        profile = request.inference_profile.model_dump()
        profile_hash = profile["profile_digest"][:20]
        for source in sources:
            key = (capability_id, source.id)
            if key in existing_by_key:
                continue
            reused = reusable_by_key.get(key)
            if reused is not None:
                job, reused_link = reused
            else:
                orchestration_key = (
                    f"agri:{run.id}:{source.id}:"
                    f"{snapshot['vision_model_version_id']}:{profile_hash}:"
                    f"a{run.retry_count}"
                )
                job = await video_analysis_port.start_or_reuse_job(
                    db,
                    video_id=source.id,
                    request=request,
                    user=user,
                    orchestration_key=orchestration_key,
                )
                reused_link = None
            link = AgricultureAnalysisVideoJob(
                run_id=run.id,
                capability_id=capability_id,
                capability_release_id=snapshot["release_id"],
                video_id=source.id,
                video_job_id=job.id,
                inference_snapshot={
                    **snapshot,
                    "inference_profile": profile,
                    "source_video_id": source.id,
                    "source_status_at_submission": source.status,
                    "video_job_id": job.id,
                    "submitted_at": datetime.now(UTC).isoformat(),
                    "capability_contract_version": "agriculture-capabilities.v1",
                    "telemetry_match_version": "nearest-telemetry.v1",
                    "aggregation_version": "agriculture-aggregation.v1",
                    "reused_completed_job": reused_link is not None,
                    "reused_from_run_id": (
                        reused_link.run_id if reused_link is not None else None
                    ),
                },
            )
            db.add(link)
            existing.append(link)
            existing_by_key[key] = link
    stage = await video_stage(db, run.id)
    stage.status = "queued" if existing else "completed"
    stage.progress = 0.0 if existing else 100.0
    stage.metrics = {"job_count": len({item.video_job_id for item in existing})}
    await db.commit()
    return existing
