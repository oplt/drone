from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

WORKLOAD_PRIORITIES = {"inference": 100, "segmentation": 90, "training": 20}


@dataclass(frozen=True)
class SchedulingCandidate:
    request_id: str
    org_id: int
    workload_type: str
    created_at: datetime
    active_leases: int = 0
    gpu_seconds_30d: float = 0
    weight: float = 1.0

    @property
    def normalized_share(self) -> float:
        return (self.active_leases * 3600 + self.gpu_seconds_30d) / max(self.weight, 0.01)


def choose_next_candidate(candidates: list[SchedulingCandidate]) -> SchedulingCandidate | None:
    """Choose by workload policy, then weighted dominant share, then FIFO."""
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda item: (
            -WORKLOAD_PRIORITIES[item.workload_type],
            item.normalized_share,
            item.created_at,
            item.request_id,
        ),
    )


def training_capacity_available(
    *, online_resources: int, active_operational: int, active_training: int, reserve: int
) -> bool:
    free = online_resources - active_operational - active_training
    return free > reserve
