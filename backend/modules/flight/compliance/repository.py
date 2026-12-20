from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.flight.compliance.models import ComplianceRecord
from backend.modules.flight.missions.flight_models import FlightEvent
from backend.modules.flight.missions.runtime_models import MissionRuntime
from backend.modules.flight.preflight.models import PreflightRun


async def get_runtime(db: AsyncSession, flight_id: str) -> MissionRuntime | None:
    return await db.scalar(
        select(MissionRuntime).where(MissionRuntime.client_flight_id == flight_id)
    )


async def get_record(db: AsyncSession, runtime_id: int) -> ComplianceRecord | None:
    return await db.scalar(
        select(ComplianceRecord).where(ComplianceRecord.mission_runtime_id == runtime_id)
    )


async def get_preflight_ack(db: AsyncSession, run_id: int | None) -> datetime | None:
    if not run_id:
        return None
    return await db.scalar(select(PreflightRun.completed_at).where(PreflightRun.id == run_id))


async def get_preflight_run(db: AsyncSession, run_id: int | None) -> PreflightRun | None:
    if not run_id:
        return None
    return await db.scalar(select(PreflightRun).where(PreflightRun.id == run_id))


async def get_event_counts(db: AsyncSession, flight_id: int | None) -> dict:
    if not flight_id:
        return {"total": 0, "by_type": {}}
    total = await db.scalar(
        select(func.count()).select_from(FlightEvent).where(FlightEvent.flight_id == flight_id)
    )
    rows = (
        await db.execute(
            select(FlightEvent.type, func.count())
            .where(FlightEvent.flight_id == flight_id)
            .group_by(FlightEvent.type)
        )
    ).all()
    return {"total": int(total or 0), "by_type": {kind: int(count) for kind, count in rows}}
