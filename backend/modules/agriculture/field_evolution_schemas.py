"""HTTP contracts for field-level geospatial-temporal crop intelligence."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class EvolutionPointOut(BaseModel):
    flight_id: str
    created_at: datetime | None = None
    area_m2: float
    count: int
    run_id: str | None = None
    model_versions: dict[str, Any] = Field(default_factory=dict)


class EvolutionFamilyOut(BaseModel):
    family: str
    label: str
    state: str
    narrative: str
    series: list[EvolutionPointOut] = Field(default_factory=list)
    net_area_delta_m2: float = 0.0
    net_area_delta_pct: float | None = None
    last_pair_status: str | None = None
    confidence: float = 0.0
    observation_types: list[str] = Field(default_factory=list)
    uncertainty: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, Any] = Field(default_factory=dict)


class InterventionOutcomeOut(BaseModel):
    zone_id: str
    name: str
    category: str
    family: str | None = None
    approved_at: datetime | None = None
    source_flight_id: str
    follow_up_flight_id: str | None = None
    before_area_m2: float = 0.0
    after_area_m2: float | None = None
    delta_area_m2: float | None = None
    outcome: str
    confidence: float = 0.0
    uncertainty: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, Any] = Field(default_factory=dict)


class FieldEvolutionGapOut(BaseModel):
    current_flight_id: str
    reference_flight_id: str
    status: str
    blockers: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    reason: str | None = None


class FieldEvolutionOut(BaseModel):
    field_id: int
    methodology_version: str
    crop_context: dict[str, Any] = Field(default_factory=dict)
    comparable_flight_count: int = 0
    families: list[EvolutionFamilyOut] = Field(default_factory=list)
    intervention_outcomes: list[InterventionOutcomeOut] = Field(default_factory=list)
    gaps: list[FieldEvolutionGapOut] = Field(default_factory=list)
    provenance: dict[str, Any] = Field(default_factory=dict)
    uncertainty: dict[str, Any] = Field(default_factory=dict)
