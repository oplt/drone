import { Button, Stack, Typography } from "@mui/material";

export function AgricultureTemporalDecisionActions({
  comparisonId,
  latestRunId,
  onCaptureDecisionReport,
  decisionReportPending,
  planId,
  onRepeatMission,
  duplicatePlanPending,
}: {
  comparisonId: string | null;
  latestRunId: string | null;
  onCaptureDecisionReport: () => void;
  decisionReportPending: boolean;
  planId: string | null;
  onRepeatMission: () => void;
  duplicatePlanPending: boolean;
}) {
  return (
    <>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
        <Button
          size="small"
          variant="outlined"
          disabled={!comparisonId || !latestRunId || decisionReportPending}
          onClick={onCaptureDecisionReport}
        >
          {decisionReportPending ? "Capturing…" : "Capture decision report"}
        </Button>
        <Button
          size="small"
          variant="outlined"
          disabled={!planId || duplicatePlanPending}
          onClick={onRepeatMission}
        >
          {duplicatePlanPending ? "Copying plan…" : "Repeat mission"}
        </Button>
      </Stack>
      {!planId ? (
        <Typography variant="caption" color="text.secondary">
          Repeat mission needs a prior mission plan for this field.
        </Typography>
      ) : (
        <Typography variant="caption" color="text.secondary">
          Creates a draft copy that must pass current validation and preflight before start.
        </Typography>
      )}
    </>
  );
}
