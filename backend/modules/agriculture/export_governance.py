"""Export filters that keep operational artifacts on human-verified sources only."""

from __future__ import annotations

from typing import Any

VERIFIED_REVIEW_STATES = frozenset({"confirmed", "relabelled"})


def filter_verified_report_features(features: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep only features backed by human-verified review states."""
    verified: list[dict[str, Any]] = []
    for feature in features:
        review_state = str(feature.get("properties", {}).get("review_state", ""))
        status = str(feature.get("properties", {}).get("status", ""))
        if review_state in VERIFIED_REVIEW_STATES:
            verified.append(feature)
            continue
        if status == "approved":
            verified.append(feature)
    return verified
