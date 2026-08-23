from __future__ import annotations

import inspect
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from backend.core.config.runtime import RuntimeSettings
from backend.entrypoints.workers.celery_app import (
    CELERY_VIDEO_ANALYSIS_QUEUE,
    CELERY_VISION_TRAINING_QUEUE,
    celery_app,
)
from backend.modules.agriculture.performance_metrics import (
    agriculture_time_to_first_finding_seconds,
    observe_time_to_first_finding,
)
from backend.modules.agriculture.routers import analysis as analysis_api
from backend.modules.agriculture.stage_operations import coordinate_rgb_inference
from backend.modules.vision_models.service.materialization import (
    MATERIALIZATION_PAGE_SIZE,
)
from backend.shared.media_frames import MAX_FRAME_BUFFER
from backend.modules.video_analysis.service.inference_prefetch import (
    MAX_INFERENCE_PREFETCH,
)


def test_decode_stride_is_the_shipped_opencv_default() -> None:
    stride = RuntimeSettings.model_fields["video_analysis_decode_stride_enabled"]
    decoder = RuntimeSettings.model_fields["video_analysis_decoder"]
    batch = RuntimeSettings.model_fields["video_analysis_inference_batch_size"]
    assert stride.default is True
    assert decoder.default == "opencv_sequential"
    assert batch.default is None


def test_memory_bounds_keep_long_videos_and_datasets_paged() -> None:
    assert MAX_FRAME_BUFFER == 2
    assert MAX_INFERENCE_PREFETCH == 8
    assert MATERIALIZATION_PAGE_SIZE == 200
    source = inspect.getsource(analysis_api.get_spatial_viewport)
    assert "le=5000" in source
    assert "le=10000" not in source


def test_analysis_http_enqueues_workers_instead_of_submitting_video_jobs() -> None:
    create_src = inspect.getsource(analysis_api.create_analysis_run)
    process_src = inspect.getsource(analysis_api.process_analysis_run)
    replay_src = inspect.getsource(analysis_api.replay_analysis_run)
    rgb_src = inspect.getsource(coordinate_rgb_inference)
    assert "ensure_video_jobs" not in create_src
    assert "ensure_video_jobs" not in process_src
    assert "ensure_video_jobs" not in replay_src
    assert "enqueue(" in create_src
    assert "ensure_run_video_jobs" in rgb_src


def test_time_to_first_finding_is_observed_once() -> None:
    run = SimpleNamespace(
        created_at=datetime.now(UTC) - timedelta(seconds=12),
        counters={},
    )
    before = agriculture_time_to_first_finding_seconds.collect()[0].samples
    observe_time_to_first_finding(run)
    observe_time_to_first_finding(run)
    assert run.counters["first_finding_observed"] is True
    assert run.counters["time_to_first_finding_seconds"] >= 12
    after = agriculture_time_to_first_finding_seconds.collect()[0].samples
    counted = [item for item in after if item.name.endswith("_count")]
    prior = [item for item in before if item.name.endswith("_count")]
    assert counted[0].value == (prior[0].value if prior else 0) + 1


def test_inference_and_training_stay_on_isolated_queues() -> None:
    routes = celery_app.conf.task_routes
    assert routes["video_analysis.process_job"]["queue"] == CELERY_VIDEO_ANALYSIS_QUEUE
    assert routes["vision_models.train"]["queue"] == CELERY_VISION_TRAINING_QUEUE
    assert CELERY_VIDEO_ANALYSIS_QUEUE != CELERY_VISION_TRAINING_QUEUE
    assert (
        routes["agriculture.process_run"]["queue"]
        != routes["vision_models.train"]["queue"]
    )
