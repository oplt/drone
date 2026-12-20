from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class CertCreate(BaseModel):
    user_id: int | None = None  # defaults to current user
    cert_type: str  # FAA_PART_107 | ICAO_RPAS | OTHER
    cert_number: str
    issued_at: datetime
    expires_at: datetime | None = None
    issuing_authority: str | None = None
    document_url: str | None = None


class CertPatch(BaseModel):
    cert_type: str | None = None
    cert_number: str | None = None
    issued_at: datetime | None = None
    expires_at: datetime | None = None
    issuing_authority: str | None = None
    document_url: str | None = None


class DeviceReadinessCreate(BaseModel):
    device_id: str
    device_name: str
    last_inspection_at: datetime | None = None
    next_inspection_due: datetime | None = None
    status: str = "airworthy"  # airworthy | grounded | limited
    notes: str | None = None


class DeviceReadinessUpdate(BaseModel):
    device_name: str | None = None
    last_inspection_at: datetime | None = None
    next_inspection_due: datetime | None = None
    status: str | None = None
    notes: str | None = None
