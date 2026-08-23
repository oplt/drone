from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

GPU_DATALOADER_WORKERS = 2


def resolve_dataloader_workers(
    configured: int,
    *,
    cuda_available: bool | None = None,
) -> int:
    if configured > 0:
        return configured
    if cuda_available is None:
        try:
            import torch

            cuda_available = bool(torch.cuda.is_available())
        except Exception:
            cuda_available = False
    return GPU_DATALOADER_WORKERS if cuda_available else 0


class VisionRuntimeSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        env_ignore_empty=True,
    )

    vision_storage_dir: str = "backend/storage/vision"
    vision_max_image_bytes: int = 20 * 1024 * 1024
    vision_max_images_per_request: int = 100
    vision_max_extraction_frames: int = 2_000
    vision_max_active_training_runs_per_org: int = 1
    vision_training_lease_seconds: int = 180
    vision_training_heartbeat_interval_seconds: int = 30
    vision_training_dataloader_workers: int = Field(default=0, ge=0, le=32)
    vision_staged_object_max_age_minutes: int = 30
    vision_release_min_map50: float = 0.25
    vision_max_map50_regression: float = 0.05
    vision_require_curation_quality: bool = True
    celery_vision_training_queue: str = "vision-training"
    celery_vision_training_time_limit_seconds: int = 6 * 60 * 60
    celery_vision_training_soft_time_limit_seconds: int = 5 * 60 * 60 + 50 * 60
    video_sahi_slice_height: int = 640
    video_sahi_slice_width: int = 640
    video_sahi_overlap_height_ratio: float = 0.2
    video_sahi_overlap_width_ratio: float = 0.2
    video_sahi_postprocess_match_threshold: float = 0.5

    def resolved_dataloader_workers(
        self, cuda_available: bool | None = None
    ) -> int:
        return resolve_dataloader_workers(
            self.vision_training_dataloader_workers,
            cuda_available=cuda_available,
        )


vision_settings = VisionRuntimeSettings()
