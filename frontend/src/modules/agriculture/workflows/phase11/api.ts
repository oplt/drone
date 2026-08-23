import { httpRequest } from "../../../../shared/api/httpClient";
import type {
  AgricultureSolutionPack,
  AgricultureSyncOp,
  AgricultureSyncResult,
  ClosedLoopState,
  OutcomeLearning,
} from "./types";

export async function listAgricultureSolutionPacks(): Promise<AgricultureSolutionPack[]> {
  return httpRequest<AgricultureSolutionPack[]>("/agriculture/solution-packs");
}

export async function assignAgricultureSolutionPack(
  fieldId: number,
  packId: string | null,
): Promise<{ field_id: number; pack_id: string | null; pack: AgricultureSolutionPack | null }> {
  return httpRequest(`/agriculture/fields/${fieldId}/solution-pack`, {
    method: "PUT",
    body: { pack_id: packId },
  });
}

export async function getAgricultureOutcomeLearning(
  fieldId: number,
): Promise<OutcomeLearning> {
  return httpRequest<OutcomeLearning>(
    `/agriculture/fields/${fieldId}/outcome-learning`,
  );
}

export async function refreshAgricultureOutcomeLearning(
  fieldId: number,
): Promise<OutcomeLearning> {
  return httpRequest<OutcomeLearning>(
    `/agriculture/fields/${fieldId}/outcome-learning/refresh`,
    { method: "POST" },
  );
}

export async function getAgricultureClosedLoop(
  fieldId: number,
): Promise<ClosedLoopState> {
  return httpRequest<ClosedLoopState>(`/agriculture/fields/${fieldId}/closed-loop`);
}

export async function executeAgricultureClosedLoopAction(
  actionId: string,
): Promise<{
  id: string;
  state: string;
  execution_result: Record<string, unknown>;
  physical_actuation: boolean;
}> {
  return httpRequest(`/agriculture/closed-loop/actions/${encodeURIComponent(actionId)}/execute`, {
    method: "POST",
  });
}

export async function syncAgricultureOps(
  ops: AgricultureSyncOp[],
): Promise<AgricultureSyncResult> {
  return httpRequest<AgricultureSyncResult>("/agriculture/sync", {
    method: "POST",
    body: { ops },
  });
}
