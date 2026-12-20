from __future__ import annotations

from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from fastapi import Depends, HTTPException

from backend.modules.platform.identity.dependencies import OrgUser, require_org_user
from backend.modules.platform.identity.models import UserRole


class Capability(StrEnum):
    MODEL_DEPLOY = "model.deploy"
    INTERVENTION_APPROVE = "intervention.approve"
    ACTION_EXPORT = "action.export"
    TRAINING_START = "training.start"
    REVIEWER_ASSIGN = "reviewer.assign"
    AGENT_TOOL_APPROVE = "agent.tool.approve"
    AGENT_EVALUATE = "agent.evaluate"
    API_KEY_MANAGE = "api_key.manage"
    OBSERVABILITY_VIEW = "observability.view"


_ORG_GOVERNANCE_ROLES = frozenset(
    {UserRole.org_admin, UserRole.ops_manager, UserRole.admin}
)
_POLICY: dict[Capability, frozenset[UserRole]] = {
    Capability.MODEL_DEPLOY: _ORG_GOVERNANCE_ROLES,
    Capability.INTERVENTION_APPROVE: _ORG_GOVERNANCE_ROLES,
    Capability.ACTION_EXPORT: _ORG_GOVERNANCE_ROLES,
    Capability.TRAINING_START: _ORG_GOVERNANCE_ROLES,
    Capability.REVIEWER_ASSIGN: _ORG_GOVERNANCE_ROLES,
    Capability.AGENT_TOOL_APPROVE: _ORG_GOVERNANCE_ROLES,
    Capability.AGENT_EVALUATE: _ORG_GOVERNANCE_ROLES,
    Capability.API_KEY_MANAGE: frozenset({UserRole.org_admin, UserRole.admin}),
    Capability.OBSERVABILITY_VIEW: frozenset({UserRole.org_admin, UserRole.admin}),
}


@dataclass(frozen=True)
class PolicyDecision:
    capability: Capability
    allowed: bool
    reason: str


def decide_capability(role: UserRole, capability: Capability) -> PolicyDecision:
    allowed = role in _POLICY[capability]
    return PolicyDecision(
        capability=capability,
        allowed=allowed,
        reason="role_allowed" if allowed else "role_not_allowed",
    )


def require_capability(
    capability: Capability,
) -> Callable[..., Coroutine[Any, Any, OrgUser]]:
    async def _require(org_user: OrgUser = Depends(require_org_user)) -> OrgUser:
        decision = decide_capability(org_user.user.role, capability)
        if not decision.allowed:
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "CAPABILITY_DENIED",
                    "message": "This action is not permitted for your role",
                    "capability": capability.value,
                },
            )
        if org_user.org_id is None and org_user.user.role != UserRole.admin:
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "ORGANIZATION_SCOPE_REQUIRED",
                    "message": "This action requires organization membership",
                    "capability": capability.value,
                },
            )
        return org_user

    return _require
