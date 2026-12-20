from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class CaptureRecordOut(BaseModel):
    id: int
    mission_id: str
    image_uri: str
    timestamp_utc: datetime
    lat: float
    lon: float
    alt_m: float | None = None
    yaw_deg: float | None = None
    pitch_deg: float | None = None
    roll_deg: float | None = None
    waypoint_seq: int | None = None
    frame_width: int | None = None
    frame_height: int | None = None
    meta_data: dict[str, Any] = Field(default_factory=dict)


class AnomalyZoneOut(BaseModel):
    id: int
    type: str
    severity: float
    confidence: float
    area_m2: float | None = None
    centroid_lat: float
    centroid_lon: float
    polygon_geojson: dict[str, Any]
    evidence_image_ids: list[Any] = Field(default_factory=list)
    meta_data: dict[str, Any] = Field(default_factory=dict)


class InspectionPointOut(BaseModel):
    id: int
    zone_id: int | None = None
    lat: float
    lon: float
    label: str
    priority: float
    meta_data: dict[str, Any] = Field(default_factory=dict)


class ProcessedFieldLayerOut(BaseModel):
    id: int
    mission_id: str
    status: str
    capture_count: int
    stitched_image_uri: str | None = None
    footprints_geojson: dict[str, Any] = Field(default_factory=dict)
    tile_manifest: dict[str, Any] = Field(default_factory=dict)
    bounds_geojson: dict[str, Any] = Field(default_factory=dict)
    resolution_m_per_px: float | None = None
    summary: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    completed_at: datetime | None = None


class IrrigationMissionSummaryOut(BaseModel):
    mission_id: str
    status: str
    capture_count: int
    captures: list[CaptureRecordOut] = Field(default_factory=list)
    layer: ProcessedFieldLayerOut | None = None
    anomaly_zones: list[AnomalyZoneOut] = Field(default_factory=list)
    inspection_points: list[InspectionPointOut] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)


class IrrigationProcessingJobOut(BaseModel):
    id: str
    mission_id: str
    input_checksum: str
    force: bool
    status: str
    celery_task_id: str | None = None
    error: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
