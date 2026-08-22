# Compute control plane

This module is the database-backed authority for shared GPU capacity. It owns GPU inventory,
lease requests, active leases, organization quotas, usage events, fair-share policy, audit
history, and Prometheus instruments. Training, video inference, and agriculture segmentation
workers acquire a lease before initializing CUDA work and release it idempotently afterward.

## Activation and worker topology

GPU scheduling is disabled by default to preserve CPU-only and single-worker deployments. Apply
the `s2t3u4v5w6x7` migration, run the `scheduling` Celery queue, then set
`COMPUTE_GPU_SCHEDULING_ENABLED=true` on GPU workers. Training and operational inference should
remain separate Celery worker pools on each GPU node so an inference request can compete for the
reserved capacity even while training workers are busy.

The scheduler does not terminate a running training process. Instead,
`COMPUTE_MIN_INFERENCE_GPU_CAPACITY` prevents training admission from consuming the configured
operational reserve. A deployment with only one GPU and a reserve of one intentionally queues all
training until capacity is added or the reserve is explicitly changed.

Workers discover logical CUDA devices through PyTorch, activate the granted device, renew leases,
and update resource liveness. Expired leases and stale requests are recovered by the 30-second
maintenance task. Resources can be drained through `PUT /admin/compute/resources/{id}/status`.

## Operations

- Tenant quota and usage: `GET /vision/compute/quota` and `/vision/compute/usage`.
- Admin inventory, usage, queue state, quota updates, and audit history live under
  `/admin/compute`.
- Alert on sustained `compute_gpu_lease_events_total{event_type="denied"}`, queue age, offline
  resources, and quota denials. GPU utilization remains available from training epoch metrics.
- Lease audit and usage tables are append-only operational evidence. The resource and request
  tables are current-state projections.

Rollback requires disabling GPU scheduling first, allowing/releasing active leases, and only then
downgrading the migration.

