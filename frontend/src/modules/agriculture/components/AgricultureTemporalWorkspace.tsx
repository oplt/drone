import { Alert, Button, Chip, Paper, Stack, Typography } from "@mui/material";
import { useNavigate } from "react-router-dom";
import {
  useAgricultureAnalysisRuns,
  useAgricultureComparisons,
  useAgricultureFieldPlans,
  useAgricultureFlight,
  useAgricultureTimeline,
  useComparableFlights,
  useCompareAgricultureFlight,
  useCreateAgricultureAnnotation,
  useCreateAgricultureReportSnapshot,
  useDuplicateAgriculturePlan,
  useReviewAgricultureObservation,
} from "../hooks";
import { useAgricultureTemporalWorkspace } from "../workflows/temporal/useAgricultureTemporalWorkspace";
import { AgricultureTemporalAnnotationPanel } from "./AgricultureTemporalAnnotationPanel";
import { AgricultureTemporalChangeList } from "./AgricultureTemporalChangeList";
import { AgricultureTemporalDecisionActions } from "./AgricultureTemporalDecisionActions";
import { AgricultureTemporalWizardControls } from "./AgricultureTemporalWizardControls";
import { FlightTimeline } from "./FlightTimeline";

export function AgricultureTemporalWorkspace({
  fieldId,
  currentFlightId,
}: {
  fieldId: number | null;
  currentFlightId: string;
}) {
  const navigate = useNavigate();
  const timeline = useAgricultureTimeline(fieldId);
  const changes = useAgricultureComparisons(currentFlightId);
  const comparable = useComparableFlights(currentFlightId);
  const currentFlight = useAgricultureFlight(currentFlightId);
  const analysisRuns = useAgricultureAnalysisRuns(currentFlightId);
  const fieldPlans = useAgricultureFieldPlans(fieldId);
  const compare = useCompareAgricultureFlight();
  const review = useReviewAgricultureObservation();
  const annotate = useCreateAgricultureAnnotation();
  const decisionReport = useCreateAgricultureReportSnapshot();
  const duplicatePlan = useDuplicateAgriculturePlan();
  const workspace = useAgricultureTemporalWorkspace({
    fieldId,
    currentFlightId,
    navigate,
    timeline,
    changes,
    comparable,
    currentFlight,
    analysisRuns,
    fieldPlans,
    compare,
    review,
    annotate,
    decisionReport,
    duplicatePlan,
  });
  const { flights, rows, wizardStep, comparisonId, referenceBlocked, lastComparison } = workspace;

  if (!fieldId) return null;
  return (
    <Paper variant="outlined" sx={{ p: 1.5 }}>
      <Stack spacing={1.5}>
        <Stack
          direction={{ xs: "column", md: "row" }}
          justifyContent="space-between"
          spacing={1}
        >
          <div>
            <Typography variant="subtitle2">
              Field timeline & change review
            </Typography>
            <Typography variant="caption" color="text.secondary">
              Comparable flights only · rejected observations stay in audit
              history
            </Typography>
          </div>
          <Stack direction="row" spacing={1}>
            <Chip
              size="small"
              variant="outlined"
              label={`${flights.length} flights`}
            />
            <Chip
              size="small"
              variant="outlined"
              label={`${rows.length} changes`}
            />
          </Stack>
        </Stack>
        {timeline.isLoading ? (
          <Typography variant="caption">Loading flight timeline…</Typography>
        ) : flights.length < 2 ? (
          <Alert severity="info">
            A second quality-approved flight is required for temporal
            comparison.
          </Alert>
        ) : (
          <>
            <AgricultureTemporalWizardControls {...workspace.wizardControls} />
            {wizardStep >= 1 && comparisonId ? (
              <>
                {referenceBlocked ? (
                  <Alert severity="warning">
                    Selected reference is not eligible for trustworthy comparison. Choose another flight or resolve blockers first.
                  </Alert>
                ) : null}
                {lastComparison?.comparability ? (
                  <Alert severity={lastComparison.comparability.eligible ? "success" : "warning"}>
                    Last compare: {lastComparison.comparability.status} (score {Number(lastComparison.comparability.score ?? 0).toFixed(2)})
                    {(lastComparison.comparability.warnings || []).length
                      ? ` · warnings: ${(lastComparison.comparability.warnings || []).join(", ")}`
                      : ""}
                  </Alert>
                ) : null}
                {lastComparison ? (
                  <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
                    {lastComparison.source_runs?.current ? <Button size="small" component="a" href={`/dashboard/agriculture/analysis/${lastComparison.source_runs.current}`}>Current source run</Button> : null}
                    {lastComparison.source_runs?.reference ? <Button size="small" component="a" href={`/dashboard/agriculture/analysis/${lastComparison.source_runs.reference}`}>Reference source run</Button> : null}
                    <Typography variant="caption" color="text.secondary" sx={{ alignSelf: "center" }}>
                      Method {String(lastComparison.methodology?.version ?? "observation_change.v1")} · {String(lastComparison.methodology?.matching ?? "same-type geometric overlap")}
                    </Typography>
                  </Stack>
                ) : null}
                <AgricultureTemporalDecisionActions {...workspace.decisionActions} />
                <FlightTimeline {...workspace.flightTimeline} />
                {workspace.changesError ? (
                  <Alert
                    severity="warning"
                    action={
                      <Button size="small" onClick={workspace.onRetryChanges}>
                        Retry
                      </Button>
                    }
                  >
                    Comparison unavailable. Select a compatible reference flight and
                    retry.
                  </Alert>
                ) : null}
                <AgricultureTemporalChangeList {...workspace.changeList} />
                <AgricultureTemporalAnnotationPanel {...workspace.annotationPanel} />
              </>
            ) : null}
          </>
        )}
      </Stack>
    </Paper>
  );
}
