from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class ComplianceUpsert(BaseModel):
    remote_id_status: str = "unknown"
    laanc_auth_number: str | None = None
    laanc_auth_expires: datetime | None = None
    notes: str | None = None


class CompliancePatch(BaseModel):
    remote_id_status: str | None = None
    laanc_auth_number: str | None = None
    laanc_auth_expires: datetime | None = None
    notes: str | None = None


class ComplianceOut(BaseModel):
    id: int
    remote_id_status: str
    laanc_auth_number: str | None
    laanc_auth_expires: datetime | None
    preflight_ack_at: datetime | None
    notes: str | None
    created_at: datetime
    updated_at: datetime
