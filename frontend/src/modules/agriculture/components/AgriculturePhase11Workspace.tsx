import { Alert, Stack } from "@mui/material";
import { AgricultureClosedLoopPanel } from "./AgricultureClosedLoopPanel";
import { AgricultureFieldEvolutionPanel } from "./AgricultureFieldEvolutionPanel";
import { AgricultureOutcomeLearningPanel } from "./AgricultureOutcomeLearningPanel";
import { AgricultureTemporalWorkspace } from "./AgricultureTemporalWorkspace";

export function AgriculturePhase11Workspace({
  fieldId,
  currentFlightId,
}: {
  fieldId: number;
  currentFlightId?: string | null;
}) {
  if (!currentFlightId) {
    return (
      <Alert severity="info">
        Compare needs at least two flights. Record another flight first.
      </Alert>
    );
  }
  return (
    <Stack spacing={2}>
      <AgricultureFieldEvolutionPanel fieldId={fieldId} />
      <AgricultureOutcomeLearningPanel fieldId={fieldId} />
      <AgricultureClosedLoopPanel fieldId={fieldId} />
      <AgricultureTemporalWorkspace fieldId={fieldId} currentFlightId={currentFlightId} />
    </Stack>
  );
}
