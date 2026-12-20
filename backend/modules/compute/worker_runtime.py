from __future__ import annotations

import asyncio
import os
import socket
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from sqlalchemy import select

from backend.core.database.session import Session
from backend.modules.agriculture.models import AgricultureAnalysisRun, AgricultureFlight
from backend.modules.compute.config import compute_settings
from backend.modules.compute.inventory_service import register_gpu_resource
from backend.modules.compute.scheduler_service import (
    GpuCapacityUnavailable,
    LeaseGrant,
    acquire_gpu_lease,
    release_gpu_lease,
    renew_gpu_lease,
)
from backend.modules.vision.inference.models import VideoAnalysisJob
from backend.modules.vision.models.models import TrainingRun, VisionProject


@dataclass(frozen=True)
class LocalGpu:
    device_id: str
    total_memory_mb: int
    capabilities: dict


def local_gpu_inventory() -> list[LocalGpu]:
    """Discover CUDA devices without making NVML a required dependency."""
    try:
        import torch

        if not torch.cuda.is_available():
            return []
        result = []
        for index in range(torch.cuda.device_count()):
            props = torch.cuda.get_device_properties(index)
            major, minor = torch.cuda.get_device_capability(index)
            result.append(
                LocalGpu(
                    device_id=str(index),
                    total_memory_mb=max(1, int(props.total_memory / (1024 * 1024))),
                    capabilities={
                        "name": props.name,
                        "compute_capability": f"{major}.{minor}",
                        "cuda": str(getattr(torch.version, "cuda", "unknown")),
                        "runtime_device": str(index),
                    },
                )
            )
        return result
    except (ImportError, RuntimeError, OSError):
        return []


async def register_local_gpus(node_name: str, worker_name: str) -> int:
    inventory = local_gpu_inventory()
    if not inventory:
        return 0
    async with Session() as db:
        for gpu in inventory:
            await register_gpu_resource(
                db,
                device_id=gpu.device_id,
                node_name=node_name,
                worker_name=worker_name,
                total_memory_mb=gpu.total_memory_mb,
                capabilities=gpu.capabilities,
            )
        await db.commit()
    return len(inventory)


def _activate_gpu(device_id: str) -> None:
    try:
        import torch

        torch.cuda.set_device(int(device_id))
    except (ImportError, RuntimeError, ValueError, OSError) as exc:
        raise GpuCapacityUnavailable(
            "GPU_ACTIVATION_FAILED", f"Assigned CUDA device {device_id} could not be activated"
        ) from exc


async def _renew_loop(lease_id: str, owner: str, stopped: asyncio.Event) -> None:
    while True:
        try:
            await asyncio.wait_for(stopped.wait(), timeout=compute_settings.gpu_heartbeat_seconds)
            return
        except TimeoutError:
            async with Session() as db:
                await renew_gpu_lease(db, lease_id, owner)
                await db.commit()


@asynccontextmanager
async def managed_gpu_lease(
    *, job_id: str, org_id: int, workload_type: str, lease_owner: str
) -> AsyncIterator[LeaseGrant | None]:
    if not compute_settings.gpu_scheduling_enabled:
        yield None
        return
    node_name = socket.gethostname()
    worker_name = os.getenv("CELERY_WORKER_NAME") or node_name
    if await register_local_gpus(node_name, worker_name) == 0:
        raise GpuCapacityUnavailable("NO_ONLINE_GPU", "No local CUDA GPU was discovered")
    async with Session() as db:
        try:
            grant = await acquire_gpu_lease(
                db,
                job_id=job_id,
                org_id=org_id,
                workload_type=workload_type,
                lease_owner=lease_owner,
                node_name=node_name,
            )
            await db.commit()
        except Exception:
            await db.commit()
            raise
    stopped = asyncio.Event()
    renewal: asyncio.Task[None] | None = None
    reason = "completed"
    try:
        _activate_gpu(grant.device_id)
        renewal = asyncio.create_task(_renew_loop(grant.lease_id, lease_owner, stopped))
        yield grant
    except BaseException:
        reason = "failed"
        raise
    finally:
        stopped.set()
        try:
            if renewal is not None:
                await renewal
        finally:
            async with Session() as db:
                await release_gpu_lease(db, grant.lease_id, lease_owner, reason=reason)
                await db.commit()


async def training_org_id(run_id: str) -> int:
    async with Session() as db:
        org_id = await db.scalar(
            select(VisionProject.org_id)
            .join(TrainingRun, TrainingRun.project_id == VisionProject.id)
            .where(TrainingRun.id == run_id)
        )
    if org_id is None:
        raise ValueError("Training run has no organization scope")
    return int(org_id)


async def video_job_org_id(job_id: str) -> int:
    async with Session() as db:
        org_id = await db.scalar(
            select(VideoAnalysisJob.org_id).where(VideoAnalysisJob.id == job_id)
        )
    if org_id is None:
        raise ValueError("Video analysis job has no organization scope")
    return int(org_id)


async def agriculture_run_org_id(run_id: str) -> int:
    async with Session() as db:
        org_id = await db.scalar(
            select(AgricultureFlight.org_id)
            .join(AgricultureAnalysisRun, AgricultureAnalysisRun.flight_id == AgricultureFlight.id)
            .where(AgricultureAnalysisRun.id == run_id)
        )
    if org_id is None:
        raise ValueError("Agriculture analysis run has no organization scope")
    return int(org_id)
