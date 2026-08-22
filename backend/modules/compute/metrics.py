from prometheus_client import Counter, Gauge, Histogram

gpu_resources = Gauge(
    "compute_gpu_resources",
    "Known GPU resources by scheduler status",
    ["status"],
)
gpu_active_leases = Gauge(
    "compute_gpu_active_leases",
    "Active GPU leases by workload class",
    ["workload_type"],
)
gpu_lease_events = Counter(
    "compute_gpu_lease_events_total",
    "GPU lease lifecycle events",
    ["event_type", "workload_type", "reason_code"],
)
gpu_lease_wait_seconds = Histogram(
    "compute_gpu_lease_wait_seconds",
    "Time from GPU request to acquisition",
    ["workload_type"],
    buckets=(0.1, 1, 5, 15, 30, 60, 120, 300, 900, 3600),
)
compute_quota_denials = Counter(
    "compute_quota_denials_total",
    "Organization compute quota denials",
    ["dimension", "workload_type"],
)
compute_gpu_seconds = Counter(
    "compute_gpu_usage_seconds_total",
    "Completed GPU lease seconds",
    ["workload_type"],
)
