from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.governance.action_models import GovernedAction
from backend.modules.governance.action_service import create_action
from backend.modules.identity.dependencies import OrgUser
from backend.modules.property_patrol.models import (
    PropertyPatrolIncident,
    PropertyPatrolSensorEvent,
    PropertyPatrolSite,
)
from backend.modules.warehouse.models.inspection import WarehouseInspectionMission
from backend.modules.warehouse.models.maps import WarehouseMap


async def create_domain_recommendation(
    db: AsyncSession,
    *,
    org_user: OrgUser,
    domain: str,
    subject_id: str,
    action_kind: str,
    recommendation: dict,
    risk_level: str,
) -> GovernedAction:
    if domain == "property_patrol":
        try:
            incident_id = int(subject_id)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Incident ID must be an integer") from exc
        incident = await db.scalar(
            select(PropertyPatrolIncident)
            .join(PropertyPatrolSite, PropertyPatrolSite.id == PropertyPatrolIncident.site_id)
            .where(
                PropertyPatrolIncident.id == incident_id,
                PropertyPatrolSite.org_id == org_user.org_id,
            )
        )
        if incident is None:
            raise HTTPException(status_code=404, detail="Property patrol incident not found")
        sensor = (
            await db.get(PropertyPatrolSensorEvent, incident.sensor_event_id)
            if incident.sensor_event_id else None
        )
        observations = [{
            "incident_id": incident.id,
            "event_type": incident.event_type,
            "severity": incident.severity,
            "confidence": incident.confidence,
            "zone_id": incident.zone_id,
            "status": incident.status,
        }]
        evidence = [{
            "video_clip_id": incident.video_clip_id,
            "snapshot_ids": incident.snapshot_ids,
            "sensor_event_id": incident.sensor_event_id,
            "sensor_signature_valid": sensor.signature_valid if sensor else None,
            "sensor_evidence_clip_id": sensor.evidence_clip_id if sensor else None,
        }]
        rule = {"source": "property_patrol", "requires_human_review": True}
        subject_type = "incident"
    else:
        try:
            mission_id = int(subject_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=422, detail="Inspection mission ID must be an integer"
            ) from exc
        mission = await db.scalar(
            select(WarehouseInspectionMission)
            .join(WarehouseMap, WarehouseMap.id == WarehouseInspectionMission.warehouse_map_id)
            .where(
                WarehouseInspectionMission.id == mission_id,
                WarehouseMap.org_id == org_user.org_id,
            )
        )
        if mission is None:
            raise HTTPException(status_code=404, detail="Warehouse inspection mission not found")
        if not mission.plan_checksum:
            raise HTTPException(status_code=409, detail="Warehouse plan checksum is required")
        observations = [{
            "inspection_mission_id": mission.id,
            "warehouse_map_id": mission.warehouse_map_id,
            "target_ids": mission.target_ids_json,
            "status": mission.status,
            "approval_status": mission.approval_status,
        }]
        evidence = [{
            "plan_checksum": mission.plan_checksum,
            "artifact_checksums": mission.artifact_checksums_json,
            "validation_result_id": mission.validation_result_id,
        }]
        rule = {
            "source": "warehouse_runtime_policy",
            "policy": mission.runtime_policy_json,
            "plan_checksum": mission.plan_checksum,
        }
        subject_type = "inspection_mission"
    return await create_action(
        db,
        org_id=org_user.org_id,
        owner_user_id=org_user.user.id,
        domain=domain,
        subject_type=subject_type,
        subject_id=subject_id,
        action_kind=action_kind,
        recommendation=recommendation,
        observation_refs=observations,
        evidence_refs=evidence,
        model_version=None,
        uncertainty={"confidence": observations[0].get("confidence")},
        operational_rule=rule,
        risk_level=risk_level,
        requires_approval=True,
        created_by_user_id=org_user.user.id,
    )
