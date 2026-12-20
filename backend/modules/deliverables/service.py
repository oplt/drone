from __future__ import annotations

import logging

from backend.core.database.session import Session
from backend.modules.deliverables.adapters import DeliverableStorage
from backend.modules.deliverables.models import ExportJob
from backend.modules.deliverables.repository import DeliverableJobRepository, ExportJobRepository
from backend.modules.flight.missions.repository import mission_runtime_repo
from backend.modules.platform.identity.models import User
from backend.modules.platform.integrations.webhooks.service import WebhookDispatchService

from .ports import DeliverableStoragePort
from .rendering import render_deliverable


class MissionExportService:
    def __init__(self, repository: ExportJobRepository | None = None) -> None:
        self.repository = repository or ExportJobRepository()

    async def create_for_user(self, *, flight_id: str, user: User) -> ExportJob | None:
        runtime = await mission_runtime_repo.get_by_client_id_for_user(flight_id, int(user.id))
        if runtime is None:
            return None
        return await self.repository.create(
            org_id=user.org_id,
            project_id=runtime.project_id,
            flight_id=flight_id,
            requested_by=int(user.id),
        )

    async def get_for_user(self, *, flight_id: str, job_id: int, user: User) -> ExportJob | None:
        job = await self.repository.get_for_flight(job_id=job_id, flight_id=flight_id)
        if job is None:
            return None
        if job.requested_by != user.id:
            return None
        if job.org_id is not None and job.org_id != user.org_id:
            return None
        return job


mission_export_service = MissionExportService()


logger = logging.getLogger(__name__)


class DeliverableGenerationJob:
    def __init__(
        self,
        repository: DeliverableJobRepository | None = None,
        storage: DeliverableStoragePort | None = None,
        notifications: WebhookDispatchService | None = None,
    ) -> None:
        self.repository = repository or DeliverableJobRepository()
        self.storage = storage or DeliverableStorage()
        self.notifications = notifications or WebhookDispatchService()

    async def run(self, deliverable_id: int) -> None:
        async with Session() as db:
            try:
                loaded = await self.repository.load_for_processing(
                    db, deliverable_id=deliverable_id
                )
                if loaded is None:
                    return
                deliverable, field = loaded
                geometry = (
                    await self.repository.geojson_geometry(db, field_id=field.id)
                    if deliverable.type == "GEOJSON"
                    else None
                )
                rendered = render_deliverable(deliverable.type, field, geometry)
                url = await self.storage.save(
                    org_id=deliverable.org_id,
                    deliverable_id=deliverable.id,
                    filename=rendered.filename,
                    content=rendered.content,
                )
                await self.repository.ready(db, deliverable=deliverable, url=url)
                await self.notifications.enqueue(
                    db,
                    org_id=deliverable.org_id,
                    event_type="deliverable.ready",
                    payload={"id": deliverable.id, "field_id": field.id, "type": deliverable.type},
                    idempotency_key=f"deliverable.ready:{deliverable.id}",
                )
                await db.commit()
                logger.info("Deliverable %s generated: %s", deliverable_id, url)
            except Exception as exc:
                await db.rollback()
                await self.repository.failed(db, deliverable_id=deliverable_id, error=str(exc))
                raise
