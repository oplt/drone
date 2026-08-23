from __future__ import annotations

from datetime import UTC, datetime, timedelta
from inspect import getsource
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from backend.modules.compute.config import compute_settings
from backend.modules.compute.models import GpuLease, GpuLeaseRequest
from backend.modules.compute.policy import (
    SchedulingCandidate,
    choose_next_candidate,
    training_capacity_available,
)
from backend.modules.compute.quota_service import (
    ComputeQuotaExceeded,
    _gpu_seconds_since,
    get_quota,
)
from backend.modules.compute.scheduler_service import (
    GpuCapacityUnavailable,
    _request_row,
    release_gpu_lease,
    renew_gpu_lease,
)
from backend.modules.vision_models.application_base import VisionConflict
from backend.modules.vision_models.compute_admission import assert_training_submission_quota


def test_operational_priority_precedes_fair_share_and_fifo() -> None:
    now = datetime.now(UTC)
    training = SchedulingCandidate("training", 1, "training", now - timedelta(minutes=5))
    inference = SchedulingCandidate(
        "inference",
        2,
        "inference",
        now,
        active_leases=10,
        gpu_seconds_30d=100_000,
    )
    assert choose_next_candidate([training, inference]) == inference

    heavy = SchedulingCandidate("heavy", 1, "training", now, gpu_seconds_30d=5000)
    light = SchedulingCandidate("light", 2, "training", now, gpu_seconds_30d=10)
    assert choose_next_candidate([heavy, light]) == light


def test_training_policy_preserves_minimum_inference_capacity() -> None:
    assert not training_capacity_available(
        online_resources=2, active_operational=0, active_training=1, reserve=1
    )
    assert training_capacity_available(
        online_resources=3, active_operational=0, active_training=1, reserve=1
    )


def test_active_lease_indexes_make_resource_and_job_acquisition_atomic() -> None:
    indexes = {item.name: item for item in GpuLease.__table__.indexes}
    resource = indexes["uq_compute_gpu_active_resource"]
    job = indexes["uq_compute_gpu_active_job"]
    assert resource.unique and job.unique
    assert str(resource.dialect_options["postgresql"]["where"]) == "released_at IS NULL"
    assert str(resource.dialect_options["sqlite"]["where"]) == "released_at IS NULL"
    assert {column.name for column in job.columns} == {"job_id", "workload_type"}


@pytest.mark.asyncio
async def test_default_quota_is_explicit_and_bounded() -> None:
    db = SimpleNamespace(get=AsyncMock(return_value=None))
    quota = await get_quota(db, 42)
    assert quota.source == "default"
    assert quota.concurrent_training_jobs == compute_settings.default_concurrent_training_jobs
    assert quota.concurrent_analyses == compute_settings.default_concurrent_analyses
    assert quota.gpu_minutes_per_day > 0


def test_quota_error_has_clear_retry_contract() -> None:
    error = ComputeQuotaExceeded("gpu_minutes_day", retry_after_seconds=120)
    assert error.status_code == 429
    assert error.code == "COMPUTE_QUOTA_GPU_MINUTES_DAY_EXCEEDED"
    assert error.retryable is True
    assert error.fields["retry_after_seconds"] == 120


@pytest.mark.asyncio
async def test_gpu_usage_is_split_at_quota_window_boundary() -> None:
    start = datetime(2026, 8, 22, tzinfo=UTC)
    now = start + timedelta(hours=2)
    result = SimpleNamespace(
        all=lambda: [(start - timedelta(hours=1), start + timedelta(minutes=30))]
    )
    db = SimpleNamespace(execute=AsyncMock(return_value=result))
    assert await _gpu_seconds_since(db, 1, start, now) == 30 * 60


@pytest.mark.asyncio
async def test_gpu_lease_renewal_rejects_lost_ownership() -> None:
    result = SimpleNamespace(rowcount=0)
    db = SimpleNamespace(execute=AsyncMock(return_value=result))
    with pytest.raises(GpuCapacityUnavailable) as caught:
        await renew_gpu_lease(db, "lease", "wrong-worker")
    assert caught.value.code == "LEASE_LOST"


@pytest.mark.asyncio
async def test_release_is_idempotent_when_lease_is_already_closed() -> None:
    lease = SimpleNamespace(released_at=datetime.now(UTC))
    db = SimpleNamespace(scalar=AsyncMock(return_value=lease))
    assert await release_gpu_lease(db, "lease", "worker") is False


@pytest.mark.asyncio
async def test_job_request_cannot_be_rebound_to_another_tenant() -> None:
    request = SimpleNamespace(
        id="request",
        org_id=1,
        state="queued",
        workload_type="inference",
    )
    db = SimpleNamespace(scalar=AsyncMock(return_value=request))
    with pytest.raises(PermissionError, match="tenant"):
        await _request_row(
            db,
            job_id="tenant-bound",
            org_id=2,
            workload_type="inference",
            node_name="node-a",
            requested_memory_mb=0,
        )


def test_request_identity_is_idempotent_per_job_and_workload() -> None:
    constraints = {item.name for item in GpuLeaseRequest.__table__.constraints}
    assert "uq_compute_gpu_request_job" in constraints


@pytest.mark.asyncio
async def test_custom_training_quota_controls_submission(monkeypatch) -> None:
    db = SimpleNamespace(scalar=AsyncMock(return_value=2))
    monkeypatch.setattr(
        "backend.modules.vision_models.compute_admission.get_quota",
        AsyncMock(return_value=SimpleNamespace(concurrent_training_jobs=2)),
    )
    user = SimpleNamespace(id=1, org_id=1)
    with pytest.raises(VisionConflict, match="quota"):
        await assert_training_submission_quota(db, user=user, org_id=1)


def test_gpu_workload_workers_are_wrapped_by_managed_leases() -> None:
    from backend.entrypoints.workers import (
        agriculture_stage_tasks,
        video_analysis_tasks,
        vision_models_tasks,
    )

    training_source = getsource(vision_models_tasks.train_vision_model)
    inference_source = getsource(video_analysis_tasks.process_video_analysis_job)
    segmentation_source = getsource(agriculture_stage_tasks._run_stage)
    assert 'workload_type="training"' in training_source
    assert 'workload_type="inference"' in inference_source
    assert 'workload_type="segmentation"' in segmentation_source


def test_inference_and_training_use_isolated_celery_queues() -> None:
    from backend.entrypoints.workers.celery_app import (
        CELERY_VIDEO_ANALYSIS_QUEUE,
        CELERY_VISION_TRAINING_QUEUE,
        celery_app,
    )

    routes = celery_app.conf.task_routes
    assert routes["video_analysis.process_job"]["queue"] == CELERY_VIDEO_ANALYSIS_QUEUE
    assert routes["vision_models.train"]["queue"] == CELERY_VISION_TRAINING_QUEUE
    assert CELERY_VIDEO_ANALYSIS_QUEUE != CELERY_VISION_TRAINING_QUEUE


def test_compute_routes_expose_tenant_usage_and_admin_operations() -> None:
    from backend.entrypoints.api.app import app

    paths = {route.path for route in app.routes}
    assert {
        "/vision/compute/quota",
        "/vision/compute/usage",
        "/admin/compute/resources",
        "/admin/compute/overview",
        "/admin/compute/audit",
    } <= paths
