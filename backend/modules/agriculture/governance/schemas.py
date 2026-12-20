from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ShadowEvaluationIn(BaseModel):
    metrics: dict[str, float] = Field(default_factory=dict)
    crop_type: str | None = None
    growth_stage: str | None = None
    sensor_type: str | None = None
    incumbent_metrics: dict[str, float] = Field(default_factory=dict)
    threshold_overrides: dict[str, float] = Field(default_factory=dict)


class DriftMonitorIn(BaseModel):
    current: dict[str, float]
    baseline: dict[str, float]
    slices: dict[str, dict[str, float]] = Field(default_factory=dict)
    warning_delta: float = Field(default=0.20, ge=0, le=1)
    retrain_delta: float = Field(default=0.35, ge=0, le=1)


class AgricultureAssistantResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    summary: str = Field(..., min_length=1, max_length=2400)
    key_points: list[str] = Field(default_factory=list, max_length=12)
    next_steps: list[str] = Field(default_factory=list, max_length=12)
    cited_source_ids: list[str] = Field(default_factory=list, max_length=64)
    risk_level: Literal["low", "medium", "high", "critical"] = "high"
    confidence: float = Field(default=0.0, ge=0, le=1)
    human_approval_required: bool = True
    abstained: bool = False
    decision_status: Literal[
        "confident", "no_evidence", "provider_unavailable", "input_stale", "model_uncertain"
    ] = "confident"
    limitations: list[str] = Field(default_factory=list, max_length=12)
