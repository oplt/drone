from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from backend.modules.agents.repository import AgentRunRepository
from backend.modules.agriculture.routers.analysis import download_dataset
from backend.modules.compute.schemas import ComputeQuotaOut, ComputeUsageOut
from backend.modules.governance.audit_service import search_operational_audit
from backend.modules.governance.models import OperationalAuditEvent
from backend.modules.governance.policy import (
    Capability,
    decide_capability,
    require_capability,
)
from backend.modules.identity.dependencies import OrgUser
from backend.modules.identity.models import UserRole
from backend.modules.property_patrol.repository import get_incident as get_property_incident


def test_capability_policy_preserves_roles_and_denies_viewers() -> None:
    assert decide_capability(UserRole.org_admin, Capability.API_KEY_MANAGE).allowed
    assert decide_capability(UserRole.ops_manager, Capability.TRAINING_START).allowed
    assert decide_capability(UserRole.ops_manager, Capability.MODEL_DEPLOY).allowed
    assert not decide_capability(UserRole.viewer, Capability.TRAINING_START).allowed
    assert not decide_capability(UserRole.pilot, Capability.OBSERVABILITY_VIEW).allowed


def test_capability_dependency_has_structured_denial() -> None:
    dependency = require_capability(Capability.MODEL_DEPLOY)
    org_user = OrgUser(
        user=SimpleNamespace(role=UserRole.viewer),
        org_id=4,
    )
    with pytest.raises(HTTPException) as caught:
        asyncio.run(dependency(org_user))
    assert caught.value.status_code == 403
    assert caught.value.detail["code"] == "CAPABILITY_DENIED"
    assert caught.value.detail["capability"] == "model.deploy"


def test_agent_run_history_query_is_tenant_scoped() -> None:
    result = MagicMock()
    result.scalars.return_value.all.return_value = []
    db = SimpleNamespace(execute=AsyncMock(return_value=result))
    asyncio.run(
        AgentRunRepository().list_for_mission(
            db,
            mission_runtime_id=99,
            org_id=7,
            user_id=3,
        )
    )
    statement = str(db.execute.await_args.args[0])
    assert "agent_runs.mission_runtime_id" in statement
    assert "agent_runs.org_id" in statement


def test_personal_user_cannot_download_org_dataset_export() -> None:
    export = SimpleNamespace(org_id=12, created_by_user_id=10)
    db = SimpleNamespace(get=AsyncMock(return_value=export))
    user = SimpleNamespace(id=10, org_id=None)
    with pytest.raises(HTTPException) as caught:
        asyncio.run(download_dataset("foreign", db=db, org_user=OrgUser(user=user, org_id=None)))
    assert caught.value.status_code == 404


def test_property_patrol_incident_lookup_is_tenant_scoped() -> None:
    db = SimpleNamespace(scalar=AsyncMock(return_value=None))
    user = SimpleNamespace(id=3, org_id=7)
    with pytest.raises(HTTPException) as caught:
        asyncio.run(get_property_incident(db, 99, user=user))
    statement = str(db.scalar.await_args.args[0])
    assert caught.value.status_code == 404
    assert "property_patrol_sites.org_id" in statement
    assert "property_patrol_incidents.id" in statement


def test_unified_audit_search_filters_across_sources() -> None:
    now = datetime.now(UTC)
    canonical = OperationalAuditEvent(
        id="canonical",
        org_id=2,
        actor_user_id=8,
        action="model.deployed",
        resource_type="vision_model_version",
        resource_id="model-v2",
        outcome="success",
        source="vision_models",
        occurred_at=now,
    )
    auth = SimpleNamespace(
        id=1,
        org_id=2,
        user_id=8,
        event="login_failed",
        created_at=now - timedelta(minutes=1),
    )
    db = SimpleNamespace(
        scalars=AsyncMock(side_effect=[[canonical], [auth], [], [], [], []])
    )
    events = asyncio.run(search_operational_audit(db, org_id=2, limit=10))
    assert [event.action for event in events] == ["model.deployed", "auth.login_failed"]
    assert events[1].outcome == "failure"


def test_usage_contract_contains_all_phase9_dimensions() -> None:
    quota = ComputeQuotaOut(
        org_id=1,
        concurrent_analyses=1,
        concurrent_training_jobs=1,
        gpu_minutes_per_day=60,
        gpu_minutes_per_month=600,
        storage_bytes=1_000_000,
        export_volume_per_month=10,
        api_requests_per_minute=60,
        scheduling_weight=1,
        source="default",
    )
    usage = ComputeUsageOut(
        org_id=1,
        active_analyses=0,
        active_training_jobs=0,
        analyses_this_month=4,
        media_processed_this_month=12,
        gpu_minutes_today=3,
        gpu_minutes_this_month=9,
        training_minutes_this_month=5,
        storage_bytes=400,
        exports_this_month=2,
        api_requests_this_minute=1,
        api_requests_this_month=20,
        queued_requests=0,
        quota=quota,
    )
    assert usage.model_dump().keys() >= {
        "storage_bytes",
        "analyses_this_month",
        "media_processed_this_month",
        "gpu_minutes_this_month",
        "training_minutes_this_month",
        "exports_this_month",
        "api_requests_this_month",
    }


def test_phase9_routes_are_registered() -> None:
    from backend.entrypoints.api.app import app

    paths = {route.path for route in app.routes}
    assert "/admin/governance/audit" in paths
    assert "/admin/compute/overview" in paths
