import {
  Alert,
  Button,
  CircularProgress,
  Divider,
  Paper,
  Stack,
  Typography,
} from "@mui/material";
import { buildReviewMapGeojson } from "../workflows/review/buildReviewMapGeojson";
import { useAgricultureReviewWorkspace } from "../workflows/review/useAgricultureReviewWorkspace";
import { AgricultureObservationReviewList } from "./AgricultureObservationReviewList";
import { AgricultureReviewMapPanel } from "./AgricultureReviewMapPanel";
import { AgricultureReviewWorkspaceHeader } from "./AgricultureReviewWorkspaceHeader";

export function AgricultureReviewWorkspace({
  runId,
}: {
  runId: string | null;
}) {
  const workspace = useAgricultureReviewWorkspace(runId);

  if (!runId)
    return (
      <Alert severity="info">
        Start post-flight analysis to open the field-health workspace.
      </Alert>
    );
  if (workspace.quality.isLoading)
    return (
      <Stack
        role="status"
        aria-live="polite"
        direction="row"
        spacing={1}
        alignItems="center"
      >
        <CircularProgress size={16} />
        <Typography variant="caption">Loading quality gate…</Typography>
      </Stack>
    );
  if (workspace.quality.isError)
    return (
      <Alert
        severity="error"
        action={
          <Button size="small" onClick={() => void workspace.quality.refetch()}>
            Retry
          </Button>
        }
      >
        Quality gate unavailable; analysis review is temporarily paused.
      </Alert>
    );

  const mapGeojson = buildReviewMapGeojson(
    workspace.layer,
    workspace.spatial.data?.geojson,
    workspace.layerData.data?.geojson,
    workspace.rows,
    workspace.prioritizedHotspots,
  );

  return (
    <Paper
      component="section"
      aria-labelledby="agriculture-health-workspace-heading"
      variant="outlined"
      sx={{ p: 1.5 }}
    >
      <Stack spacing={1.5}>
        <AgricultureReviewWorkspaceHeader
          runId={runId}
          quality={workspace.quality}
          spatial={workspace.spatial}
          spatialLayers={workspace.spatialLayers}
          rowsCount={workspace.rows.length}
          pageCount={workspace.pageCursors.length}
          totalObservations={workspace.observations.data?.total}
          layer={workspace.layer}
          onLayerChange={workspace.setLayer}
          threshold={workspace.threshold}
          onThresholdChange={workspace.setThreshold}
          minSeverity={workspace.minSeverity}
          onSeverityChange={workspace.setMinSeverity}
        />
        <AgricultureReviewMapPanel
          runId={runId}
          geojson={mapGeojson}
          layerKind={workspace.layer === "quality" ? "quality" : "observations"}
          selectedId={workspace.linkedObservationId}
          onSelect={workspace.linkObservation}
        />
        {workspace.layerData.isError ? (
          <Alert severity="info">
            This layer has no persisted GeoJSON yet; unresolved issues remain in
            the review list.
          </Alert>
        ) : null}
        <Divider />
        <AgricultureObservationReviewList
          layer={workspace.layer}
          observations={workspace.observations}
          rows={workspace.rows}
          visibleRows={workspace.visibleRows}
          virtualized={workspace.virtualized}
          linkedObservationId={workspace.linkedObservationId}
          linkObservation={workspace.linkObservation}
          reviewOpen={workspace.reviewOpen}
          selected={workspace.selected}
          focusEvidence={workspace.focusEvidence}
          closeReview={workspace.closeReview}
          pageCursors={workspace.pageCursors}
          setPageCursors={workspace.setPageCursors}
        />
      </Stack>
    </Paper>
  );
}
