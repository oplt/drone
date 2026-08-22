from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ComputeSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        env_ignore_empty=True,
        env_prefix="COMPUTE_",
    )

    gpu_scheduling_enabled: bool = False
    gpu_lease_ttl_seconds: int = Field(default=180, ge=30, le=3600)
    gpu_heartbeat_seconds: int = Field(default=30, ge=5, le=600)
    gpu_resource_stale_seconds: int = Field(default=120, ge=30, le=3600)
    gpu_request_stale_seconds: int = Field(default=600, ge=60, le=86_400)
    gpu_retry_after_seconds: int = Field(default=15, ge=1, le=600)
    min_inference_gpu_capacity: int = Field(default=1, ge=0, le=64)
    scheduler_batch_size: int = Field(default=500, ge=10, le=5000)
    default_concurrent_analyses: int = Field(default=4, ge=1, le=1000)
    default_concurrent_training_jobs: int = Field(default=1, ge=1, le=100)
    default_gpu_minutes_per_day: int = Field(default=1440, ge=1)
    default_gpu_minutes_per_month: int = Field(default=20_000, ge=1)
    default_storage_bytes: int = Field(default=20 * 1024 * 1024 * 1024, ge=1)
    default_export_volume_per_month: int = Field(default=3000, ge=1)
    default_api_requests_per_minute: int = Field(default=600, ge=1)


compute_settings = ComputeSettings()
