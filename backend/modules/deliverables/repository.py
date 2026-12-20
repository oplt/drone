from __future__ import annotations

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database.session import Session
from backend.modules.agriculture.fields.models import Field
from backend.modules.deliverables.models import ExportJob, FieldDeliverable


class ExportJobRepository:
    async def create(
        self,
        *,
        org_id: int | None,
        project_id: int | None,
        flight_id: str,
        requested_by: int,
    ) -> ExportJob:
        job = ExportJob(
            org_id=org_id,
            project_id=project_id,
            flight_id=flight_id,
            requested_by=requested_by,
            status="pending",
        )
        async with Session() as db:
            db.add(job)
            await db.flush()
            await db.commit()
            await db.refresh(job)
        return job

    async def get_for_flight(self, *, job_id: int, flight_id: str) -> ExportJob | None:
        async with Session() as db:
            return await db.scalar(
                select(ExportJob).where(ExportJob.id == job_id, ExportJob.flight_id == flight_id)
            )


class DeliverableJobRepository:
    async def load_for_processing(
        self, db: AsyncSession, *, deliverable_id: int
    ) -> tuple[FieldDeliverable, Field] | None:
        deliverable = await db.get(FieldDeliverable, deliverable_id)
        if deliverable is None:
            raise ValueError(f"FieldDeliverable {deliverable_id} not found")
        if deliverable.status == "ready" and deliverable.url:
            return None
        field = await db.get(Field, deliverable.field_id)
        if field is None:
            raise ValueError(f"Field {deliverable.field_id} not found")
        deliverable.status = "processing"
        deliverable.error = None
        await db.commit()
        return deliverable, field

    async def geojson_geometry(self, db: AsyncSession, *, field_id: int) -> dict | None:
        result = await db.execute(
            text("SELECT ST_AsGeoJSON(boundary)::json FROM fields WHERE id = :id"),
            {"id": field_id},
        )
        return result.scalar()

    async def ready(self, db: AsyncSession, *, deliverable: FieldDeliverable, url: str) -> None:
        deliverable.url = url
        deliverable.status = "ready"
        deliverable.error = None
        await db.flush()

    async def failed(self, db: AsyncSession, *, deliverable_id: int, error: str) -> None:
        deliverable = await db.get(FieldDeliverable, deliverable_id)
        if deliverable is not None and deliverable.status != "ready":
            deliverable.status = "failed"
            deliverable.error = error[:512]
            await db.commit()
