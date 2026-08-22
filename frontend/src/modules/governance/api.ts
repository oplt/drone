import { httpRequest } from "../../shared/api/httpClient";
import type { EvaluationDataset, GovernedAction } from "./types";

export function fetchGovernedActions(filters: { state?: string; domain?: string } = {}) {
  const params = new URLSearchParams({ limit: "200" });
  if (filters.state) params.set("state", filters.state);
  if (filters.domain) params.set("domain", filters.domain);
  return httpRequest<GovernedAction[]>(`/governance/actions?${params.toString()}`);
}

export function reviewGovernedAction(
  action: GovernedAction,
  decision: "approve" | "reject",
  reason: string,
) {
  return httpRequest<GovernedAction>(`/governance/actions/${action.id}/review`, {
    method: "POST",
    body: { decision, reason, payload_checksum: action.payload_checksum },
  });
}

export function fetchEvaluationDatasets() {
  return httpRequest<EvaluationDataset[]>("/governance/evaluation-datasets");
}
