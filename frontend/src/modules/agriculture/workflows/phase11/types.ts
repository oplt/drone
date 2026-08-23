export type AgricultureSolutionPack = {
  id: string;
  label: string;
  description: string;
  capability_ids: string[];
  sensors: string[];
  capture_requirements: Record<string, unknown>;
  models: Array<{
    capability_id: string;
    label: string;
    requires_model: boolean;
    limitations: string[];
  }>;
  metrics: string[];
  recommended_layers: string[];
  action_templates: string[];
  limitations: string[];
  version: string;
};

export type OutcomeLearningRow = {
  zone_id: string;
  name: string;
  family: string | null;
  zone_outcome: string;
  signal: "helped" | "not_helped" | "inconclusive" | "model_error" | string;
  observation_ids: string[];
  field_outcome_status: string | null;
  action_id: string | null;
  action_state: string | null;
  action_kind: string | null;
  follow_up_flight_id: string | null;
  enqueue_active_learning: boolean;
  uncertainty: Record<string, unknown>;
};

export type OutcomeLearning = {
  field_id: number;
  methodology_version: string;
  summary: Record<string, number>;
  rows: OutcomeLearningRow[];
  feedback: {
    auto_retrain: boolean;
    never_activates_models?: boolean;
    active_learning_candidates: Array<Record<string, unknown>>;
  };
  uncertainty: Record<string, unknown>;
};

export type ClosedLoopStage = {
  id: string;
  status: string;
  [key: string]: unknown;
};

export type ClosedLoopState = {
  field_id: number;
  methodology_version: string;
  stages: ClosedLoopStage[];
  proposals: Array<{
    id: string;
    action_kind: string;
    state: string;
    risk_level: string;
    physical_actuation: boolean;
    execution_allowed: boolean;
  }>;
  fail_safe: Record<string, unknown>;
  uncertainty: Record<string, unknown>;
};

export type AgricultureSyncOp = {
  id: string;
  kind: "observation_review" | "zone_approval" | "zone_update";
  target_id: string;
  expected_review_state?: string | null;
  expected_revision?: number | null;
  payload: Record<string, unknown>;
  created_at?: string;
};

export type AgricultureSyncConflict = {
  op_id: string;
  kind: string;
  target_id: string;
  reason: string;
  server_state: Record<string, unknown>;
  client_expected: Record<string, unknown>;
};

export type AgricultureSyncResult = {
  applied: string[];
  conflicts: AgricultureSyncConflict[];
  ignored: string[];
};

export function capabilitiesInPack<T extends { id: string }>(
  capabilities: T[],
  pack: AgricultureSolutionPack | null | undefined,
): T[] {
  if (!pack) return capabilities;
  const allowed = new Set(pack.capability_ids);
  return capabilities.filter((item) => allowed.has(item.id));
}
