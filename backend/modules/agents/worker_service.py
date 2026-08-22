"""Application service for agent worker execution."""

from __future__ import annotations

from typing import Any, cast

from sqlalchemy import select

from backend.core.database.session import Session
from backend.modules.agents.context_builders import (
    build_field_survey_context,
    build_livestock_plan_context,
    build_patrol_incident_context,
    build_property_patrol_incident_context,
    build_warehouse_inspection_context,
    build_warehouse_scan_context,
)
from backend.modules.agents.schemas import AgentContext, AgentPhase, MissionAgentId
from backend.modules.agents.service import mission_agent_service
from backend.modules.livestock.models import Herd, HerdTask
from backend.modules.missions.flight_models import Flight
from backend.modules.missions.runtime_models import MissionRuntime
from backend.modules.patrol.models import PatrolIncident
from backend.modules.property_patrol.models import (
    PropertyPatrolIncident,
    PropertyPatrolSite,
    PropertyPatrolTemplate,
)
from backend.modules.warehouse.models import WarehouseInspectionMission, WarehouseMap


async def _resolve_context_scope(db: Any, context: AgentContext) -> AgentContext:
    """Attach durable tenant ownership to internally scheduled agent work."""
    if context.org_id is not None or context.user_id is not None:
        return context
    payload = context.structured_payload
    org_id: int | None = None
    user_id: int | None = None
    if context.mission_runtime_id is not None or context.client_flight_id:
        statement = select(MissionRuntime)
        if context.mission_runtime_id is not None:
            statement = statement.where(MissionRuntime.id == context.mission_runtime_id)
        else:
            statement = statement.where(MissionRuntime.client_flight_id == context.client_flight_id)
        runtime = await db.scalar(statement)
        if runtime is not None:
            org_id, user_id = runtime.org_id, runtime.user_id
    elif payload.get("warehouse_map_id"):
        warehouse_map = await db.get(WarehouseMap, int(payload["warehouse_map_id"]))
        if warehouse_map is not None:
            org_id, user_id = warehouse_map.org_id, warehouse_map.owner_id
    elif payload.get("inspection_mission_id"):
        row = await db.execute(
            select(WarehouseMap.org_id, WarehouseMap.owner_id)
            .join(
                WarehouseInspectionMission,
                WarehouseInspectionMission.warehouse_map_id == WarehouseMap.id,
            )
            .where(WarehouseInspectionMission.id == int(payload["inspection_mission_id"]))
        )
        resolved = row.one_or_none()
        if resolved is not None:
            org_id, user_id = resolved
    elif payload.get("property_patrol_incident_id"):
        row = await db.execute(
            select(PropertyPatrolSite.org_id, PropertyPatrolSite.owner_id)
            .join(
                PropertyPatrolIncident,
                PropertyPatrolIncident.site_id == PropertyPatrolSite.id,
            )
            .where(PropertyPatrolIncident.id == int(payload["property_patrol_incident_id"]))
        )
        resolved = row.one_or_none()
        if resolved is not None:
            org_id, user_id = resolved
    elif payload.get("patrol_incident_id"):
        org_id = await db.scalar(
            select(Flight.org_id)
            .join(PatrolIncident, PatrolIncident.flight_id == Flight.id)
            .where(PatrolIncident.id == int(payload["patrol_incident_id"]))
        )
    elif payload.get("livestock_task_id"):
        org_id = await db.scalar(
            select(Herd.org_id)
            .join(HerdTask, HerdTask.herd_id == Herd.id)
            .where(HerdTask.id == int(payload["livestock_task_id"]))
        )
    return context.model_copy(update={"org_id": org_id, "user_id": user_id})


async def _hydrate_context(
    db: Any, agent_id: MissionAgentId, context: AgentContext
) -> AgentContext:
    payload = dict(context.structured_payload)
    if agent_id == MissionAgentId.PRIVATE_PATROL and payload.get("patrol_incident_id"):
        payload.update(
            await build_patrol_incident_context(
                db,
                incident_id=int(payload["patrol_incident_id"]),
                org_id=context.org_id,
                user_id=context.user_id,
            )
        )
    elif agent_id == MissionAgentId.PROPERTY_PATROL and payload.get("property_patrol_incident_id"):
        payload.update(
            await build_property_patrol_incident_context(
                db,
                incident_id=int(payload["property_patrol_incident_id"]),
                org_id=context.org_id,
                user_id=context.user_id,
            )
        )
    elif agent_id == MissionAgentId.WAREHOUSE_SCAN and payload.get("warehouse_map_id"):
        payload.update(
            await build_warehouse_scan_context(
                db,
                warehouse_map_id=int(payload["warehouse_map_id"]),
                capture_result=payload.get("capture_result"),
                client_flight_id=context.client_flight_id,
                org_id=context.org_id,
                user_id=context.user_id,
            )
        )
    elif agent_id == MissionAgentId.WAREHOUSE_INSPECTION and payload.get("inspection_mission_id"):
        payload.update(
            await build_warehouse_inspection_context(
                db,
                inspection_mission_id=int(payload["inspection_mission_id"]),
                org_id=context.org_id,
                user_id=context.user_id,
            )
        )
    elif agent_id == MissionAgentId.FIELD_SURVEY:
        payload.update(
            await build_field_survey_context(
                db,
                mission_runtime_id=context.mission_runtime_id,
                client_flight_id=context.client_flight_id,
                extra=payload,
                org_id=context.org_id,
                user_id=context.user_id,
            )
        )
    elif agent_id == MissionAgentId.LIVESTOCK and payload.get("livestock_task_id"):
        payload.update(
            await build_livestock_plan_context(
                db,
                task_id=int(payload["livestock_task_id"]),
                mission_plan=dict(payload.get("mission_plan") or {}),
            )
        )
    return context.model_copy(update={"structured_payload": payload})


async def _apply_side_effects(
    db: Any,
    *,
    agent_id: MissionAgentId,
    context: AgentContext,
    result_text: str,
    structured: dict[str, Any] | None,
) -> None:
    if result_text and agent_id == MissionAgentId.PRIVATE_PATROL:
        incident_id = context.structured_payload.get("patrol_incident_id")
        if incident_id is not None:
            incident = await db.get(PatrolIncident, int(incident_id))
            if incident is not None:
                summary = dict(incident.summary or {})
                summary["llm_summary"] = result_text
                if structured:
                    summary["llm_structured"] = structured
                incident.summary = summary
                await db.flush()
    if result_text and agent_id == MissionAgentId.PROPERTY_PATROL:
        incident_id = context.structured_payload.get("property_patrol_incident_id")
        if incident_id is not None:
            incident = await db.get(PropertyPatrolIncident, int(incident_id))
            if incident is not None:
                incident.llm_summary = result_text
                await db.flush()


async def execute_agent(agent_id: MissionAgentId, context: AgentContext) -> dict[str, Any]:
    async with Session() as db:
        context = await _resolve_context_scope(db, context)
        hydrated = await _hydrate_context(db, agent_id, context)
        result = await mission_agent_service.run(agent_id, hydrated, db=db, persist=True)
        if result.status == "ok" and result.text:
            await _apply_side_effects(
                db,
                agent_id=agent_id,
                context=hydrated,
                result_text=result.text,
                structured=result.structured,
            )
        await db.commit()
        return cast(dict[str, Any], result.model_dump(mode="json"))


async def summarize_property_patrol_incident(*, incident_id: int) -> dict[str, Any]:
    async with Session() as db:
        incident = await db.get(PropertyPatrolIncident, incident_id)
        if incident is None:
            return {"status": "missing"}
        site = await db.get(PropertyPatrolSite, incident.site_id)
        if site is None:
            return {"status": "missing"}
        template = await db.scalar(
            select(PropertyPatrolTemplate)
            .where(PropertyPatrolTemplate.site_id == incident.site_id)
            .order_by(PropertyPatrolTemplate.updated_at.desc())
        )
        if template is not None and not template.llm_summary_enabled:
            return {"status": "disabled"}
    context = AgentContext(
        org_id=site.org_id,
        user_id=site.owner_id,
        phase=AgentPhase.ON_EVENT,
        mission_type="property_patrol",
        structured_payload={"property_patrol_incident_id": incident_id},
    )
    return await execute_agent(MissionAgentId.PROPERTY_PATROL, context)
