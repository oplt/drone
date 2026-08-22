export type GovernedActionEvent = {
  id: string;
  event_type: string;
  from_state: string | null;
  to_state: string;
  reason: string | null;
  actor_user_id: number | null;
  created_at: string;
};

export type GovernedAction = {
  id: string;
  org_id: number | null;
  domain: "agriculture" | "property_patrol" | "warehouse" | "agent";
  subject_type: string;
  subject_id: string;
  action_kind: string;
  state: string;
  recommendation: Record<string, unknown>;
  observation_refs: unknown[];
  evidence_refs: unknown[];
  model_version: string | null;
  uncertainty: Record<string, unknown>;
  operational_rule: Record<string, unknown>;
  risk_level: "low" | "medium" | "high" | "critical";
  requires_approval: boolean;
  payload_checksum: string;
  reviewed_by_user_id: number | null;
  review_reason: string | null;
  execution_result: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  events: GovernedActionEvent[];
};

export type EvaluationComparison = {
  reviewed: number;
  average_score: number | null;
  policy_violations: number;
  successful_executions: number;
};

export type EvaluationDataset = {
  id: string;
  name: string;
  version: number;
  description: string | null;
  status: string;
  production_profile_id: string | null;
  candidate_profile_id: string | null;
  comparison: {
    production: EvaluationComparison;
    candidate: EvaluationComparison;
  };
  regression: { passed: boolean; criteria: string };
  item_count: number;
  pending_count: number;
  items: unknown[];
};
