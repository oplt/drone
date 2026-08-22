# Phase 10: Agents and verified computer-vision action loop

Phase 10 adds a tenant-scoped control plane around domain evidence. It does not
copy agriculture, patrol, or warehouse records into a generic domain table.
Those modules remain authoritative; `governed_actions` stores stable subject,
observation, and evidence references plus the policy and model snapshots needed
to review a recommendation.

## Lifecycle

`Observation -> Recommendation -> Approval -> Execution -> Audit`

- `GovernedAction` is the common recommendation envelope and state machine.
- `GovernedActionEvent` is its append-only transition history.
- Agriculture recommendations accept only confirmed/relabelled findings with
  canonical evidence and approved applicable agronomy rules.
- Patrol incident and warehouse inspection adapters derive evidence references
  from their existing domain records.
- `AgentToolCall` applies the same lifecycle to external agent actions.
- The existing canonical operational audit also records creation, review,
  dispatch, completion, denial, and evaluation-review events.

Approvals bind to `payload_checksum`. Review and execution both recompute the
protected payload checksum; changed evidence, rules, risk, recommendation, or
tool arguments invalidate the approval. Execution also requires an idempotency
key.

## Agent tool policy

The tool registry is an allowlist in `backend/modules/governance/tool_policy.py`.
It supports:

- safe read-only auto-approval;
- approval at or above a risk threshold;
- unconditional human approval;
- unconditional denial.

Unknown tools are denied. Agent-reported risk may raise the registry baseline,
never lower it. Email, integrations, exports, plan modification, and physical
commands use the durable webhook outbox after approval. Approval itself never
performs the external action. The provider reports the eventual success or
failure back into the action timeline.

## APIs

- `POST /agriculture/recommendations`
- `POST|GET /governance/actions`
- `GET /governance/actions/{id}`
- `POST /governance/actions/{id}/review`
- `POST /governance/tool-calls`
- `POST /governance/tool-calls/{id}/execute`
- `POST /governance/tool-calls/{id}/result`
- `POST|GET /governance/evaluation-datasets`
- `GET /governance/evaluation-datasets/{id}`
- `POST /governance/evaluation-datasets/{id}/items`
- `POST /governance/evaluation-items/{id}/review`
- `GET /governance/evaluation-items?review_status=pending`
- `POST /governance/evaluation-datasets/{id}/freeze`

## Agent evaluation

Agent runs now persist bounded, redacted prompt and input snapshots alongside
their final structured output. Evaluation datasets link production and
candidate runs without duplicating run records. Each queue item records tool
choices, human score, correction, policy violation, and execution result.
Dataset responses calculate candidate-versus-production score and violation
counts and expose a conservative regression gate. A dataset cannot be frozen
while annotations remain pending.

## Review UI

`/dashboard/governance` provides a common review queue for agriculture, patrol,
warehouse, and agent actions. `GovernanceReviewCard` consistently renders
evidence, recommendation, policy/uncertainty, approve/reject reason, execution
state, and audit history. A second tab summarizes human-reviewed agent datasets
and candidate regression status.

## Deployment

Apply Alembic revision `u4v5w6x7y8z9`. Configure an organization webhook
subscription for `agent.tool.execution_requested` before executing external
tools. Consumers must use `tool_call_id` and the execution idempotency key when
reporting outcomes.
