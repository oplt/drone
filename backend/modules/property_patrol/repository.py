"""Persistence port for Property Patrol application services."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from backend.core.authz.visibility import org_or_owner_visibility
from backend.modules.property_patrol.models import (
    PropertyPatrolIncident,
    PropertyPatrolRun,
    PropertyPatrolSensorEvent,
    PropertyPatrolSite,
    PropertyPatrolTemplate,
)


def _site_visible(user: Any) -> ColumnElement[bool]:
    return org_or_owner_visibility(
        org_column=PropertyPatrolSite.org_id,
        owner_column=PropertyPatrolSite.owner_id,
        user_org_id=getattr(user, "org_id", None),
        user_id=int(user.id),
    )


async def get_site(db: AsyncSession, site_id: int, *, user: object) -> PropertyPatrolSite:
    site = await db.scalar(
        select(PropertyPatrolSite).where(PropertyPatrolSite.id == site_id, _site_visible(user))
    )
    if site is None:
        raise HTTPException(status_code=404, detail="Property Patrol Mission site not found")
    return site


async def list_sites(
    db: AsyncSession, *, user: object, limit: int, offset: int
) -> list[PropertyPatrolSite]:
    stmt = (
        select(PropertyPatrolSite)
        .where(_site_visible(user))
        .order_by(PropertyPatrolSite.updated_at.desc(), PropertyPatrolSite.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list((await db.scalars(stmt)).all())


async def get_template(
    db: AsyncSession, template_id: int, *, user: object
) -> PropertyPatrolTemplate:
    template = await db.scalar(
        select(PropertyPatrolTemplate)
        .join(PropertyPatrolSite, PropertyPatrolSite.id == PropertyPatrolTemplate.site_id)
        .where(PropertyPatrolTemplate.id == template_id, _site_visible(user))
    )
    if template is None:
        raise HTTPException(status_code=404, detail="Property Patrol Mission template not found")
    return template


async def list_templates(
    db: AsyncSession, *, user: object, site_id: int | None, limit: int, offset: int
) -> list[PropertyPatrolTemplate]:
    stmt = (
        select(PropertyPatrolTemplate)
        .join(PropertyPatrolSite, PropertyPatrolSite.id == PropertyPatrolTemplate.site_id)
        .where(_site_visible(user))
        .order_by(PropertyPatrolTemplate.updated_at.desc(), PropertyPatrolTemplate.id.desc())
    )
    if site_id is not None:
        stmt = stmt.where(PropertyPatrolTemplate.site_id == site_id)
    return list((await db.scalars(stmt.limit(limit).offset(offset))).all())


async def list_runs(
    db: AsyncSession, *, user: object, site_id: int | None, limit: int, offset: int
) -> list[PropertyPatrolRun]:
    stmt = (
        select(PropertyPatrolRun)
        .join(PropertyPatrolSite, PropertyPatrolSite.id == PropertyPatrolRun.site_id)
        .where(_site_visible(user))
        .order_by(PropertyPatrolRun.updated_at.desc(), PropertyPatrolRun.id.desc())
    )
    if site_id is not None:
        stmt = stmt.where(PropertyPatrolRun.site_id == site_id)
    return list((await db.scalars(stmt.limit(limit).offset(offset))).all())


async def get_run(db: AsyncSession, mission_run_id: int, *, user: object) -> PropertyPatrolRun:
    run = await db.scalar(
        select(PropertyPatrolRun)
        .join(PropertyPatrolSite, PropertyPatrolSite.id == PropertyPatrolRun.site_id)
        .where(PropertyPatrolRun.id == mission_run_id, _site_visible(user))
    )
    if run is None:
        raise HTTPException(status_code=404, detail="Property Patrol Mission run not found")
    return run


async def list_sensor_events(
    db: AsyncSession, *, user: object, site_id: int | None, limit: int, offset: int
) -> list[PropertyPatrolSensorEvent]:
    stmt = (
        select(PropertyPatrolSensorEvent)
        .join(PropertyPatrolSite, PropertyPatrolSite.id == PropertyPatrolSensorEvent.site_id)
        .where(_site_visible(user))
        .order_by(
            PropertyPatrolSensorEvent.created_at.desc(),
            PropertyPatrolSensorEvent.id.desc(),
        )
    )
    if site_id is not None:
        stmt = stmt.where(PropertyPatrolSensorEvent.site_id == site_id)
    return list((await db.scalars(stmt.limit(limit).offset(offset))).all())


async def find_sensor_event(
    db: AsyncSession, *, site_id: int, external_event_id: str
) -> PropertyPatrolSensorEvent | None:
    return await db.scalar(
        select(PropertyPatrolSensorEvent).where(
            PropertyPatrolSensorEvent.site_id == site_id,
            PropertyPatrolSensorEvent.external_event_id == external_event_id,
        )
    )


async def latest_template(db: AsyncSession, *, site_id: int) -> PropertyPatrolTemplate | None:
    return await db.scalar(
        select(PropertyPatrolTemplate)
        .where(PropertyPatrolTemplate.site_id == site_id)
        .order_by(PropertyPatrolTemplate.updated_at.desc())
    )


async def list_incidents(
    db: AsyncSession, *, user: object, site_id: int | None, limit: int, offset: int
) -> list[PropertyPatrolIncident]:
    stmt = (
        select(PropertyPatrolIncident)
        .join(PropertyPatrolSite, PropertyPatrolSite.id == PropertyPatrolIncident.site_id)
        .where(_site_visible(user))
        .order_by(PropertyPatrolIncident.updated_at.desc(), PropertyPatrolIncident.id.desc())
    )
    if site_id is not None:
        stmt = stmt.where(PropertyPatrolIncident.site_id == site_id)
    return list((await db.scalars(stmt.limit(limit).offset(offset))).all())


async def get_incident(
    db: AsyncSession, incident_id: int, *, user: object
) -> PropertyPatrolIncident:
    incident = await db.scalar(
        select(PropertyPatrolIncident)
        .join(PropertyPatrolSite, PropertyPatrolSite.id == PropertyPatrolIncident.site_id)
        .where(PropertyPatrolIncident.id == incident_id, _site_visible(user))
    )
    if incident is None:
        raise HTTPException(status_code=404, detail="Property Patrol Mission incident not found")
    return incident
