from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.flight.compliance import repository
from backend.modules.flight.compliance.models import ComplianceRecord
from backend.modules.flight.compliance.schemas import (
    ComplianceOut,
    CompliancePatch,
    ComplianceUpsert,
)
from backend.modules.flight.missions.runtime_models import MissionRuntime


def as_response(record: ComplianceRecord) -> ComplianceOut:
    return ComplianceOut(
        id=record.id,
        remote_id_status=record.remote_id_status,
        laanc_auth_number=record.laanc_auth_number,
        laanc_auth_expires=record.laanc_auth_expires,
        preflight_ack_at=record.preflight_ack_at,
        notes=record.notes,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


async def require_runtime(db: AsyncSession, flight_id: str) -> MissionRuntime:
    runtime = await repository.get_runtime(db, flight_id)
    if runtime is None:
        raise HTTPException(status_code=404, detail="Mission not found")
    return runtime


async def require_record(db: AsyncSession, runtime: MissionRuntime) -> ComplianceRecord:
    record = await repository.get_record(db, runtime.id)
    if record is None:
        raise HTTPException(status_code=404, detail="No compliance record for this mission")
    return record


async def upsert(db: AsyncSession, flight_id: str, payload: ComplianceUpsert) -> ComplianceOut:
    runtime = await require_runtime(db, flight_id)
    record = await repository.get_record(db, runtime.id)
    preflight_ack_at = await repository.get_preflight_ack(db, runtime.preflight_run_id)
    if record is None:
        record = ComplianceRecord(
            org_id=runtime.org_id,
            mission_runtime_id=runtime.id,
            remote_id_status=payload.remote_id_status,
            laanc_auth_number=payload.laanc_auth_number,
            laanc_auth_expires=payload.laanc_auth_expires,
            preflight_ack_at=preflight_ack_at,
            notes=payload.notes,
        )
        db.add(record)
    else:
        record.remote_id_status = payload.remote_id_status
        record.laanc_auth_number = payload.laanc_auth_number
        record.laanc_auth_expires = payload.laanc_auth_expires
        record.notes = payload.notes
        if record.preflight_ack_at is None and preflight_ack_at is not None:
            record.preflight_ack_at = preflight_ack_at
    await db.commit()
    await db.refresh(record)
    return as_response(record)


async def get(db: AsyncSession, flight_id: str) -> ComplianceOut:
    runtime = await require_runtime(db, flight_id)
    return as_response(await require_record(db, runtime))


async def patch(db: AsyncSession, flight_id: str, payload: CompliancePatch) -> ComplianceOut:
    runtime = await require_runtime(db, flight_id)
    record = await require_record(db, runtime)
    for key in ("remote_id_status", "laanc_auth_number", "laanc_auth_expires", "notes"):
        value = getattr(payload, key)
        if value is not None:
            setattr(record, key, value)
    await db.commit()
    await db.refresh(record)
    return as_response(record)


async def summary(db: AsyncSession, flight_id: str) -> dict[str, Any]:
    runtime = await require_runtime(db, flight_id)
    comp = await repository.get_record(db, runtime.id)
    pf = await repository.get_preflight_run(db, runtime.preflight_run_id)
    preflight_data = (
        {
            "overall_status": pf.overall_status,
            "base_checks": pf.base_checks,
            "mission_checks": pf.mission_checks,
            "critical_failures": pf.critical_failures,
            "summary": pf.summary,
            "completed_at": pf.completed_at.isoformat() if pf.completed_at else None,
        }
        if pf
        else None
    )
    return {
        "mission": {
            "flight_id": runtime.client_flight_id,
            "mission_type": runtime.mission_type,
            "mission_name": runtime.mission_name,
            "state": runtime.state,
            "started_at": runtime.started_at.isoformat() if runtime.started_at else None,
            "ended_at": runtime.ended_at.isoformat() if runtime.ended_at else None,
            "operator_note": runtime.operator_note,
        },
        "compliance": {
            "id": comp.id,
            "remote_id_status": comp.remote_id_status,
            "laanc_auth_number": comp.laanc_auth_number,
            "laanc_auth_expires": comp.laanc_auth_expires.isoformat()
            if comp.laanc_auth_expires
            else None,
            "preflight_ack_at": comp.preflight_ack_at.isoformat()
            if comp.preflight_ack_at
            else None,
            "notes": comp.notes,
            "created_at": comp.created_at.isoformat(),
            "updated_at": comp.updated_at.isoformat(),
        }
        if comp
        else None,
        "preflight": preflight_data,
        "events_summary": await repository.get_event_counts(db, runtime.flight_id),
    }
