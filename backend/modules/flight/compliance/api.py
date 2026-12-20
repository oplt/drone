"""Compliance record endpoints for mission runtimes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from backend.core.database.session import Session
from backend.modules.flight.compliance import service
from backend.modules.flight.compliance.schemas import (
    ComplianceOut,
    CompliancePatch,
    ComplianceUpsert,
)
from backend.modules.platform.identity.dependencies import require_user

router = APIRouter(prefix="/missions", tags=["compliance"])


@router.post("/{flight_id}/compliance", response_model=ComplianceOut, status_code=201)
async def upsert_compliance(
    flight_id: str, payload: ComplianceUpsert, _user=Depends(require_user)
) -> ComplianceOut:
    async with Session() as db:
        return await service.upsert(db, flight_id, payload)


@router.get("/{flight_id}/compliance", response_model=ComplianceOut)
async def get_compliance(flight_id: str, _user=Depends(require_user)) -> ComplianceOut:
    async with Session() as db:
        return await service.get(db, flight_id)


@router.patch("/{flight_id}/compliance", response_model=ComplianceOut)
async def patch_compliance(
    flight_id: str, payload: CompliancePatch, _user=Depends(require_user)
) -> ComplianceOut:
    async with Session() as db:
        return await service.patch(db, flight_id, payload)


@router.get("/{flight_id}/compliance/summary")
async def compliance_summary(flight_id: str, _user=Depends(require_user)) -> dict[str, Any]:
    async with Session() as db:
        return await service.summary(db, flight_id)
