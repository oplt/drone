"""Agriculture pipeline latency metrics that must not grow prometheus_metrics.py."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from prometheus_client import Histogram

agriculture_time_to_first_finding_seconds = Histogram(
    "agriculture_time_to_first_finding_seconds",
    "Seconds from analysis run creation to first persisted observation",
    buckets=(5.0, 15.0, 30.0, 60.0, 120.0, 300.0, 600.0, 1800.0),
)


def observe_time_to_first_finding(run: Any) -> None:
    counters = dict(run.counters or {})
    if counters.get("first_finding_observed"):
        return
    started = getattr(run, "created_at", None)
    if started is None:
        return
    if started.tzinfo is None:
        started = started.replace(tzinfo=UTC)
    elapsed = (datetime.now(UTC) - started).total_seconds()
    if elapsed < 0:
        return
    agriculture_time_to_first_finding_seconds.observe(elapsed)
    counters["first_finding_observed"] = True
    counters["time_to_first_finding_seconds"] = round(elapsed, 3)
    run.counters = counters
