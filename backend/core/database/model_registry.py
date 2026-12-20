"""Register all module-owned ORM mappings with the shared SQLAlchemy base."""

from __future__ import annotations

import logging
import threading
from importlib import import_module

logger = logging.getLogger(__name__)

_MODEL_MODULES = (
    "backend.modules.agriculture.models",
    "backend.modules.agriculture.fields.field_context_models",
    "backend.modules.agriculture.workflow_models",
    "backend.modules.agriculture.temporal.models",
    "backend.modules.agriculture.sensor_models",
    "backend.modules.agriculture.p4_models",
    "backend.modules.agriculture.p5_models",
    "backend.modules.agriculture.interventions.intervention_models",
    "backend.modules.agriculture.governance.governance_models",
    "backend.modules.agents.models",
    "backend.modules.alerts.models",
    "backend.modules.automation.models",
    "backend.modules.flight.compliance.models",
    "backend.modules.compute.models",
    "backend.modules.deliverables.models",
    "backend.modules.agriculture.fields.models",
    "backend.modules.flight.fleet.models",
    "backend.modules.flight.geofences.models",
    "backend.modules.governance.models",
    "backend.modules.governance.action_models",
    "backend.modules.platform.identity.models",
    "backend.modules.platform.integrations.webhooks.models",
    "backend.modules.agriculture.irrigation.models",
    "backend.modules.imagery.mapping.models",
    "backend.modules.flight.missions.command_models",
    "backend.modules.flight.missions.flight_models",
    "backend.modules.flight.missions.runtime_models",
    "backend.modules.platform.organizations.models",
    "backend.modules.patrol.config_models",
    "backend.modules.patrol.models",
    "backend.modules.patrol.property.models",
    "backend.modules.flight.preflight.models",
    "backend.modules.platform.settings.models",
    "backend.modules.flight.telemetry.models",
    "backend.modules.vision.inference.models",
    "backend.modules.vision.models.models",
    "backend.modules.workflow_events.models",
)

_registered = False
_register_lock = threading.RLock()


def register_models() -> None:
    """Import all ORM model modules exactly once.

    The previous implementation marked the registry as complete before imports ran.
    If one import failed, later calls became no-ops and SQLAlchemy metadata stayed
    partially registered. This function now marks registration complete only after
    every module imports successfully and is safe to call from concurrent startup
    paths.
    """
    global _registered

    if _registered:
        return

    with _register_lock:
        if _registered:
            return

        for module_name in _MODEL_MODULES:
            import_module(module_name)
            logger.debug("Registered ORM model module %s", module_name)

        _registered = True
