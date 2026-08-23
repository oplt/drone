import { Alert, Button, Stack } from "@mui/material";
import type { AgriculturePreflightSnapshot } from "../types";
import { AgricultureServerPreflightPanel } from "./AgricultureServerPreflightPanel";

export function AgriculturePlannerLaunchActions({
  preflight,
  disabled,
  isValid,
  onEvaluate,
  onAcknowledge,
  onStart,
  planStatus,
  preflightStatus,
  acknowledged,
}: {
  preflight: AgriculturePreflightSnapshot | null;
  disabled: boolean;
  isValid: boolean;
  onEvaluate: () => void;
  onAcknowledge: () => void;
  onStart: () => void;
  planStatus: string | null;
  preflightStatus: string | null;
  acknowledged: boolean;
}) {
  return (
    <>
      <AgricultureServerPreflightPanel snapshot={preflight} />
      <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
        <Button type="submit" variant="outlined" disabled={disabled || !isValid}>
          Generate and save plan
        </Button>
        <Button
          type="button"
          variant="outlined"
          onClick={onEvaluate}
          disabled={disabled || planStatus !== "validated"}
        >
          Refresh server pre-flight
        </Button>
        <Button
          type="button"
          variant="outlined"
          onClick={onAcknowledge}
          disabled={disabled || preflightStatus !== "pass" || acknowledged}
        >
          Acknowledge checklist
        </Button>
        <Button
          type="button"
          variant="contained"
          onClick={onStart}
          disabled={disabled || planStatus !== "validated" || !acknowledged}
        >
          Start agriculture flight
        </Button>
      </Stack>
      {planStatus === "invalid" ? (
        <Alert severity="error">
          Plan is invalid. Adjust the parameters or exclusion zones.
        </Alert>
      ) : null}
      {preflightStatus === "blocked" ? (
        <Alert severity="warning">
          All blocking pre-flight checks must pass before launch.
        </Alert>
      ) : null}
      {acknowledged ? (
        <Alert severity="success">
          Agriculture pre-flight acknowledged. Snapshot expires shortly.
        </Alert>
      ) : null}
    </>
  );
}
