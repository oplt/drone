from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.database.base import Base
from backend.modules.vision_models.dataset_models import new_uuid
from backend.modules.vision_models.training_models import ModelVersion, TrainingRun


class ActiveLearningCandidate(Base):
    __tablename__ = "vision_active_learning_candidates"
    __table_args__ = (
        CheckConstraint(
            "review_state IN ('pending', 'accepted', 'dismissed')",
            name="ck_vision_active_learning_review_state",
        ),
        CheckConstraint("score >= 0 AND score <= 1", name="ck_vision_active_learning_score"),
        UniqueConstraint(
            "scope_key",
            "dedupe_fingerprint",
            "model_version",
            name="uq_vision_active_learning_dedupe",
        ),
        Index(
            "ix_vision_active_learning_queue",
            "scope_key",
            "review_state",
            "score",
        ),
        Index(
            "ix_vision_active_learning_filters",
            "scope_key",
            "observation_class",
            "model_version",
            "created_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    scope_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    org_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True, index=True
    )
    source_observation_id: Mapped[str] = mapped_column(
        ForeignKey("agriculture_observations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_evidence_id: Mapped[str | None] = mapped_column(
        ForeignKey("agriculture_observation_evidence.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    source_run_id: Mapped[str] = mapped_column(
        ForeignKey("agriculture_analysis_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    vision_model_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("vision_model_versions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    model_version: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    observation_class: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    field_id: Mapped[int] = mapped_column(
        ForeignKey("fields.id", ondelete="CASCADE"), nullable=False, index=True
    )
    score: Mapped[float] = mapped_column(Float, nullable=False)
    reasons: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    reason_codes: Mapped[str] = mapped_column(String(512), nullable=False, default="||")
    signal_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    evidence_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    dedupe_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    review_state: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    dismissal_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    accepted_dataset_id: Mapped[str | None] = mapped_column(
        ForeignKey("vision_datasets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    accepted_image_id: Mapped[str | None] = mapped_column(
        ForeignKey("vision_dataset_images.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class TrainingEpochMetric(Base):
    __tablename__ = "vision_training_epoch_metrics"
    __table_args__ = (
        UniqueConstraint(
            "training_run_id", "attempt", "epoch", name="uq_vision_training_epoch_metric"
        ),
        CheckConstraint("attempt > 0", name="ck_vision_epoch_metric_attempt_positive"),
        CheckConstraint("epoch > 0", name="ck_vision_epoch_metric_epoch_positive"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    training_run_id: Mapped[str] = mapped_column(
        ForeignKey("vision_training_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    epoch: Mapped[int] = mapped_column(Integer, nullable=False)
    train_loss: Mapped[float | None] = mapped_column(Float)
    val_loss: Mapped[float | None] = mapped_column(Float)
    precision: Mapped[float | None] = mapped_column(Float)
    recall: Mapped[float | None] = mapped_column(Float)
    map50: Mapped[float | None] = mapped_column(Float)
    map50_95: Mapped[float | None] = mapped_column(Float)
    epoch_duration_seconds: Mapped[float | None] = mapped_column(Float)
    learning_rate: Mapped[float | None] = mapped_column(Float)
    gpu_utilization: Mapped[float | None] = mapped_column(Float)
    gpu_memory_mb: Mapped[float | None] = mapped_column(Float)
    raw_metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    training_run: Mapped[TrainingRun] = relationship()


class VisionModelReleaseReview(Base):
    __tablename__ = "vision_model_release_reviews"
    __table_args__ = (UniqueConstraint("model_version_id", name="uq_vision_model_release_review"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    model_version_id: Mapped[str] = mapped_column(
        ForeignKey("vision_model_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    leakage_reviewed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    model_version: Mapped[ModelVersion] = relationship()
