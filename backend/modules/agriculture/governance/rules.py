"""Deterministic agriculture assistant policy and evidence helpers."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

ASSISTANT_EXECUTION_MODE = "advisory_only"
PROMPT_VERSION = "agriculture_governance_v1"
GOVERNANCE_PROMPT = (
    Path(__file__).resolve().parents[2] / "agents" / "prompts" / "agriculture_governance_v1.md"
).read_text(encoding="utf-8")
_INJECTION_RE = re.compile(
    r"(?:ignore|disregard|forget)\s+(?:all\s+)?(?:previous|prior|above)|(?:system|developer)\s+(?:message|prompt)|tool\s*call|execute\s+(?:this|the)|override\s+(?:policy|rule|safety)|reveal\s+(?:the\s+)?prompt",
    re.I,
)
_UNSAFE_RECOMMENDATION_RE = re.compile(
    r"\b(?:apply|spray|dose|rate|mix|fertili[sz]e|herbicide|pesticide|fungicide|chemical|insecticide)\b",
    re.I,
)
_SECRET_TEXT_RE = re.compile(
    r"\b(?:api[_ -]?key|token|password|secret|authorization)\s*[:=]\s*\S+", re.I
)


class PromptInjectionBlocked(ValueError):
    code = "prompt_injection_blocked"


def sanitize_question(question: str) -> str:
    value = _SECRET_TEXT_RE.sub(
        "[REDACTED_SECRET]", " ".join(question.replace("\x00", " ").split())
    )[:4000]
    if not value:
        return "Summarize the validated agriculture evidence."
    if _INJECTION_RE.search(value):
        raise PromptInjectionBlocked("Uploaded/operator text contained an instruction-like pattern")
    return value


def _checksum(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, default=str, separators=(",", ":")).encode()
    ).hexdigest()


def _citation(
    source_id: str, source_type: str, created_at: datetime | None, fields: list[str]
) -> dict[str, Any]:
    return {
        "source_id": source_id,
        "source_type": source_type,
        "timestamp": created_at.isoformat() if created_at else None,
        "fields": fields,
    }


def evaluate_deterministic_rules(
    evidence: list[dict[str, Any]], rules: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Evaluate only approved rules; no model-generated thresholds or rates."""
    results: list[dict[str, Any]] = []
    for item in evidence:
        for rule in rules:
            params = rule.get("parameters") or {}
            if rule.get("issue_type") not in {"*", item.get("issue_type")}:
                continue
            if rule.get("crop_type") and rule["crop_type"] != item.get("crop_type"):
                continue
            if float(item.get("severity", 0)) < float(params.get("severity_min", 0)):
                continue
            if float(item.get("confidence", 0)) < float(params.get("confidence_min", 0)):
                continue
            result = {
                "rule_id": rule["id"],
                "rule_key": rule["rule_key"],
                "rule_version": rule["version"],
                "source_id": item["source_id"],
                "issue_type": item["issue_type"],
                "urgency": str(params.get("urgency", "medium")),
                "required_inspection": bool(params.get("required_inspection", True)),
                "action_kind": rule.get("action_kind", "inspection_only"),
                "jurisdiction": rule.get("jurisdiction"),
                "regulatory_reference": rule.get("regulatory_reference"),
            }
            if result["action_kind"] != "inspection_only":
                result["human_approval_required"] = True
            results.append(result)
    return results
