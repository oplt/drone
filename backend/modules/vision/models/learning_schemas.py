from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class ActiveLearningReason(BaseModel):
    code: str
    contribution: float
    value: float | str | bool | None = None
    explanation: str


class ActiveLearningCandidateOut(BaseModel):
    id: str
    source_observation_id: str
    source_evidence_id: str | None
    source_run_id: str
    model_version: str
    observation_class: str
    field_id: int
    score: float
    reasons: list[ActiveLearningReason]
    evidence: dict[str, Any]
    review_state: Literal["pending", "accepted", "dismissed"]
    duplicate_count: int
    dismissal_reason: str | None
    accepted_dataset_id: str | None
    accepted_image_id: str | None
    created_at: datetime
    updated_at: datetime


class ActiveLearningCandidatePage(BaseModel):
    items: list[ActiveLearningCandidateOut]
    total: int
    offset: int
    limit: int


class ScoreRunOut(BaseModel):
    source_run_id: str
    scored: int
    created: int
    updated: int


class CandidateDismissRequest(BaseModel):
    candidate_ids: list[str] = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=3, max_length=1000)
    confirm_bulk: bool = False

    @model_validator(mode="after")
    def require_bulk_confirmation(self) -> CandidateDismissRequest:
        if len(set(self.candidate_ids)) > 1 and not self.confirm_bulk:
            raise ValueError("Bulk dismissal requires confirm_bulk=true")
        return self


class CandidateMaterializeRequest(BaseModel):
    candidate_ids: list[str] = Field(min_length=1, max_length=100)
    target_project_id: str
    dataset_id: str | None = None
    clone_from_dataset_id: str | None = None
    confirm_bulk: bool = False

    @model_validator(mode="after")
    def validate_destination(self) -> CandidateMaterializeRequest:
        if self.dataset_id and self.clone_from_dataset_id:
            raise ValueError("Choose an existing draft or clone source, not both")
        if len(set(self.candidate_ids)) > 1 and not self.confirm_bulk:
            raise ValueError("Bulk import requires confirm_bulk=true")
        return self


class CandidateMaterializeOut(BaseModel):
    dataset_id: str
    dataset_version: int
    added: int
    duplicates: int
    candidate_ids: list[str]
    labeling_url: str


class TrainingEpochMetricOut(BaseModel):
    attempt: int
    epoch: int
    train_loss: float | None
    val_loss: float | None
    precision: float | None
    recall: float | None
    map50: float | None
    map50_95: float | None
    epoch_duration_seconds: float | None
    learning_rate: float | None
    gpu_utilization: float | None
    gpu_memory_mb: float | None
    recorded_at: datetime


class TrainingMetricSeriesOut(BaseModel):
    run_id: str
    series: list[TrainingEpochMetricOut]


class ReleaseReviewRequest(BaseModel):
    approved: bool
    leakage_reviewed: bool
    note: str = Field(min_length=3, max_length=2000)


class ReleaseGateCheck(BaseModel):
    code: str
    passed: bool
    explanation: str


class ReleaseGateOut(BaseModel):
    model_version_id: str
    eligible: bool
    policy_version: str
    checks: list[ReleaseGateCheck]
    failed_reasons: list[str]
    reviewer: dict[str, Any] | None
    production_model_version_id: str | None


class DriftBucket(BaseModel):
    label: str
    count: int


class ModelDriftFeedbackOut(BaseModel):
    model_version: str
    observation_count: int
    confirmation_rate: float | None
    rejection_rate: float | None
    relabel_rate: float | None
    active_learning_candidate_rate: float | None
    confidence_distribution: list[DriftBucket]
    class_distribution: list[DriftBucket]
    field_distribution: list[DriftBucket]
    crop_distribution: list[DriftBucket]
    environment_distribution: list[DriftBucket]
