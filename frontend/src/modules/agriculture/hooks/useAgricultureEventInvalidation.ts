import { useCallback, useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  useWorkflowEventStream,
  type WorkflowEventConnection,
  type WorkflowEventEnvelope,
} from "../../../shared/api/useWorkflowEventStream";
import { agricultureKeys } from "../workflows/queryKeys";
import {
  agricultureEventInvalidationKeys,
  invalidateAgricultureQueries,
} from "../workflows/invalidation";

export function useAgricultureEventInvalidation(
  runId: string | null,
): WorkflowEventConnection {
  const client = useQueryClient();
  const onEvent = useCallback(
    (event: WorkflowEventEnvelope) => {
      if (!runId) return;
      invalidateAgricultureQueries(
        client,
        agricultureEventInvalidationKeys(event.event_type, { runId }),
      );
    },
    [client, runId],
  );
  const connection = useWorkflowEventStream(
    runId
      ? `/agriculture/analysis-runs/${encodeURIComponent(runId)}/events`
      : null,
    onEvent,
  );
  useEffect(() => {
    if (!runId) return;
    client.setQueryData(agricultureKeys.eventsConnection(runId), connection);
  }, [client, connection, runId]);
  return connection;
}
