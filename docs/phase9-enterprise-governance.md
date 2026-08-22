# Phase 9 enterprise governance

## Tenant-isolation audit

All public ID lookups must resolve through an organization-owned root. A missing or
foreign object is returned as `404` so callers cannot use response differences to
enumerate another organization.

| Resource | Authoritative scope | Enforcement |
| --- | --- | --- |
| Fields | `fields.org_id`, with owner fallback for personal workspaces | `FieldRepository.get_owned` and `ownership_clause` |
| Agriculture flights | `agriculture_flights.org_id` | `AgricultureRepository.get_flight` / `_owned_flight` |
| Agriculture runs | parent flight organization | `AgricultureRepository.get_run` |
| Agriculture media and evidence | parent flight organization | `_owned_media`, `_owned_flight`, and evidence repository joins |
| Agriculture exports | `agriculture_export_jobs.org_id`; creator for personal workspaces | `_owned_export` |
| Agriculture dataset exports | `agriculture_dataset_exports.org_id`; creator for personal workspaces | `/datasets/{id}/download` ownership guard |
| Vision datasets and training runs | parent `vision_projects.org_id` | `VisionRepository` scoped joins |
| Vision model versions | `vision_models.org_id` and parent project | `VisionRepository.get_model_version` |
| Agent runs | persisted `agent_runs.org_id` / `user_id` | scoped agent-run repository query |
| Agent context resources | organization or personal owner of mission/map | scoped context-builder queries |
| Automations | `mission_templates.org_id` | template ownership guard before template/run access |
| API keys | `api_keys.org_id` | organization filter plus `api_key.manage` capability |
| Audit records | direct `org_id` or an already-authorized parent | admin-only unified search and domain audit guards |

The Phase 9 regression suite covers the newly discovered agent-history and personal
dataset-export gaps. Existing agriculture, Vision, video, field, export, and API-key
tests continue to characterize their scoped repository paths.

## Capability policy

Roles remain the identity contract. Sensitive operations are authorized by named
capabilities so the backend decision can be tested without duplicating role checks:

- `model.deploy`
- `intervention.approve`
- `action.export`
- `training.start`
- `reviewer.assign`
- `agent.tool.approve`
- `api_key.manage`
- `observability.view`

System administrators retain all capabilities. Organization administrators retain
all organization governance capabilities. Operations managers can govern operational
and model workflows, but cannot manage credentials or view system observability.

## Unified audit contract

`GET /admin/governance/audit` merges the canonical operational audit ledger with
auth, workflow, agriculture review/governance, and agent-run history. It accepts
organization, user, action, resource type, time range, and outcome filters. New API
key activity, dataset freezes, training requests, and model deployment actions are
written to the canonical append-only ledger.

## Usage and metering definitions

The organization dashboard reports monthly values for storage, analyses, processed
media, GPU time, training time, exports, and API calls. These are operational usage
signals, not invoices.

Candidate billable units are defined as follows:

| Unit | Definition | Current status |
| --- | --- | --- |
| Processed video minute | unique successfully completed video analysis input duration, counted once per selected billable analysis profile | needs duration reconciliation and reprocessing policy |
| Mapped hectare | unique field area included in a successfully completed mapping/agriculture run | needs overlap and replay deduplication policy |
| Training GPU minute | exclusive acquired GPU lease seconds for `training`, divided by 60 | measured; correction ledger still required |
| Storage GB-month | tenant-owned byte-hours integrated over the billing month | current dashboard is a point-in-time byte total |
| Premium export | successfully completed export in a separately priced format | product pricing classification not yet configured |
| Premium automation | successfully completed externally visible automation execution | approval and outcome taxonomy must stabilize first |

Billing integration stays disabled until all units have versioned definitions,
idempotent event keys, replay/refund rules, a correction ledger, reconciliation under
1% variance for two consecutive billing periods, and an explicit pricing owner.

## SCIM activation gate

SCIM is intentionally not implemented without a contracted enterprise requirement.
Activation requires an identified identity provider, supported SCIM version and
features, group-to-role mapping, deactivate/delete semantics, tenant-domain ownership,
security review, and an enterprise rollout/rollback owner. OIDC remains the current
enterprise provisioning foundation.
