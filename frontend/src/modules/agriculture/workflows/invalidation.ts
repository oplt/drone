import type { QueryClient } from "@tanstack/react-query";
import {
  agricultureInvalidationKeys,
  agricultureKeys,
} from "./queryKeys";

export type AgricultureMutationScope = {
  flightId?: string | null;
  runId?: string | null;
  observationId?: string | null;
};

export type AgricultureMutationName =
  | "uploadMedia"
  | "ackAlert"
  | "assignAlert"
  | "reviewObservation"
  | "mergeFindings"
  | "splitFinding";

const RUN_TERMINAL_EVENTS = new Set([
  "run.completed",
  "run.failed",
  "run.cancelled",
]);

export function agricultureMutationInvalidationKeys(
  mutation: AgricultureMutationName,
  scope: AgricultureMutationScope = {},
): ReadonlyArray<readonly unknown[]> {
  switch (mutation) {
    case "uploadMedia":
      return [agricultureKeys.mediaInventory(scope.flightId ?? null)];
    case "ackAlert":
    case "assignAlert":
      return [agricultureInvalidationKeys.alerts()];
    case "reviewObservation":
      return [
        agricultureKeys.observations(scope.runId ?? null),
        agricultureKeys.findings(scope.runId ?? null),
        agricultureKeys.evidence(scope.observationId ?? null),
      ];
    case "mergeFindings":
    case "splitFinding":
      return [
        agricultureKeys.findings(scope.runId ?? null),
        agricultureKeys.observations(scope.runId ?? null),
      ];
    default:
      return [];
  }
}

export function agricultureEventInvalidationKeys(
  eventType: string,
  scope: { runId: string | null },
): ReadonlyArray<readonly unknown[]> {
  const { runId } = scope;
  if (eventType.startsWith("export.")) {
    return [agricultureKeys.exports(runId)];
  }
  if (RUN_TERMINAL_EVENTS.has(eventType)) {
    return [
      agricultureKeys.analysisRun(runId),
      agricultureKeys.qualityRun(runId),
      agricultureKeys.observations(runId),
      agricultureKeys.findings(runId),
      agricultureKeys.report(runId),
      agricultureKeys.stage(runId),
      agricultureKeys.fusion(runId),
    ];
  }
  if (eventType === "stage.completed") {
    return [
      agricultureKeys.analysisRun(runId),
      agricultureKeys.qualityRun(runId),
      agricultureKeys.stage(runId),
      agricultureKeys.observations(runId),
      agricultureKeys.findings(runId),
      agricultureKeys.fusion(runId),
    ];
  }
  if (eventType.startsWith("run.") || eventType.startsWith("stage.")) {
    return [
      agricultureKeys.analysisRun(runId),
      agricultureKeys.qualityRun(runId),
      agricultureKeys.stage(runId),
    ];
  }
  return [agricultureKeys.analysisRun(runId)];
}

export function invalidateAgricultureQueries(
  client: QueryClient,
  keys: ReadonlyArray<readonly unknown[]>,
): void {
  for (const queryKey of keys) {
    void client.invalidateQueries({ queryKey });
  }
}

export function invalidateAgricultureMutation(
  client: QueryClient,
  mutation: AgricultureMutationName,
  scope: AgricultureMutationScope = {},
): void {
  invalidateAgricultureQueries(
    client,
    agricultureMutationInvalidationKeys(mutation, scope),
  );
}
