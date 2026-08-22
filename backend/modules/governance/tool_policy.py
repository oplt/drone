from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ToolPolicyMode(StrEnum):
    ALWAYS_APPROVE = "always_approve"
    RISK_THRESHOLD = "risk_threshold"
    AUTO_APPROVE_READ_ONLY = "auto_approve_read_only"
    DENY = "deny"


@dataclass(frozen=True)
class ToolPolicy:
    mode: ToolPolicyMode
    risk_level: str
    reason: str
    read_only: bool = False
    threshold: str | None = None


@dataclass(frozen=True)
class ToolPolicyDecision:
    policy: ToolPolicy
    allowed: bool
    requires_approval: bool


_RISK_RANK = {"low": 0, "medium": 1, "high": 2, "critical": 3}

# This is deliberately an allowlist. An unregistered tool is prohibited rather
# than silently inheriting a permissive default.
TOOL_POLICIES: dict[str, ToolPolicy] = {
    "evidence.read": ToolPolicy(
        ToolPolicyMode.AUTO_APPROVE_READ_ONLY,
        "low",
        "Bounded evidence retrieval is read-only",
        read_only=True,
    ),
    "notification.send_email": ToolPolicy(
        ToolPolicyMode.ALWAYS_APPROVE, "medium", "Email has an external recipient"
    ),
    "external_task.create": ToolPolicy(
        ToolPolicyMode.RISK_THRESHOLD,
        "medium",
        "External task creation requires review at medium risk or above",
        threshold="medium",
    ),
    "mission.plan.modify": ToolPolicy(
        ToolPolicyMode.ALWAYS_APPROVE, "high", "Operational plans require human review"
    ),
    "export.trigger": ToolPolicy(
        ToolPolicyMode.ALWAYS_APPROVE, "high", "Exports may disclose tenant data"
    ),
    "integration.webhook.emit": ToolPolicy(
        ToolPolicyMode.ALWAYS_APPROVE, "medium", "Integration calls leave the platform"
    ),
    "drone.command.execute": ToolPolicy(
        ToolPolicyMode.ALWAYS_APPROVE, "critical", "Physical commands require human review"
    ),
    "safety.disable": ToolPolicy(
        ToolPolicyMode.DENY, "critical", "Disabling safety controls is prohibited"
    ),
}


def decide_tool_policy(tool_name: str, *, requested_risk: str | None = None) -> ToolPolicyDecision:
    configured = TOOL_POLICIES.get(tool_name)
    if configured is None:
        configured = ToolPolicy(
            ToolPolicyMode.DENY, "high", "Tool is not present in the approved registry"
        )
    requested = requested_risk or configured.risk_level
    if requested not in _RISK_RANK:
        raise ValueError("risk_level must be low, medium, high, or critical")
    # Agent-supplied risk may escalate the registry baseline, never lower it.
    risk = max((configured.risk_level, requested), key=_RISK_RANK.__getitem__)
    policy = ToolPolicy(
        mode=configured.mode,
        risk_level=risk,
        reason=configured.reason,
        read_only=configured.read_only,
        threshold=configured.threshold,
    )
    if policy.mode == ToolPolicyMode.DENY:
        return ToolPolicyDecision(policy, allowed=False, requires_approval=False)
    if policy.mode == ToolPolicyMode.AUTO_APPROVE_READ_ONLY:
        return ToolPolicyDecision(policy, allowed=policy.read_only, requires_approval=False)
    if policy.mode == ToolPolicyMode.ALWAYS_APPROVE:
        return ToolPolicyDecision(policy, allowed=True, requires_approval=True)
    threshold = policy.threshold or "medium"
    return ToolPolicyDecision(
        policy,
        allowed=True,
        requires_approval=_RISK_RANK[risk] >= _RISK_RANK[threshold],
    )
