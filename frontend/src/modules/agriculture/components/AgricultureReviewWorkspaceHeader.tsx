import { Alert, Button, Chip, Collapse, Stack, Typography } from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import ExpandLessIcon from "@mui/icons-material/ExpandLess";
import { useState } from "react";
import type { UseQueryResult } from "@tanstack/react-query";
import type {
  AgricultureAnalysisQuality,
  AgricultureSpatialLayers,
  AgricultureSpatialViewport,
} from "../workflows/analysis/types";
import { HealthLayerSwitcher } from "./HealthLayerSwitcher";
import { RGBProductPanel } from "./RGBProductPanel";

export function AgricultureReviewWorkspaceHeader({
  runId,
  quality,
  spatial,
  spatialLayers,
  rowsCount,
  pageCount,
  totalObservations,
  layer,
  onLayerChange,
  threshold,
  onThresholdChange,
  minSeverity,
  onSeverityChange,
}: {
  runId: string;
  quality: UseQueryResult<AgricultureAnalysisQuality>;
  spatial: UseQueryResult<AgricultureSpatialViewport>;
  spatialLayers: UseQueryResult<AgricultureSpatialLayers>;
  rowsCount: number;
  pageCount: number;
  totalObservations: number | undefined;
  layer: string;
  onLayerChange: (value: string) => void;
  threshold: number;
  onThresholdChange: (value: number) => void;
  minSeverity: number;
  onSeverityChange: (value: number) => void;
}) {
  const [showTechnicalDetails, setShowTechnicalDetails] = useState(false);
  const summary = quality.data?.summary ?? {};
  return (
    <>
      <Stack
        direction={{ xs: "column", md: "row" }}
        justifyContent="space-between"
        spacing={1}
      >
        <div>
          <Typography
            id="agriculture-health-workspace-heading"
            variant="subtitle2"
          >
            Field map
          </Typography>
          <Typography variant="caption" color="text.secondary">
            Ranked problem areas first · run {runId}
          </Typography>
        </div>
        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
          {quality.data?.status === "blocked" ? (
            <Chip size="small" color="error" label="Quality blocked" />
          ) : (
            <Chip
              size="small"
              color={
                quality.data?.status === "warning"
                  ? "warning"
                  : "success"
              }
              label={`Quality ${quality.data?.status ?? "pending"}`}
            />
          )}
          <Chip
            size="small"
            variant="outlined"
            label={`Issues ${rowsCount}`}
          />
        </Stack>
      </Stack>
      {quality.data?.status === "blocked" ? (
        <Alert severity="error">
          This run did not pass quality checks. Review evidence and reflight
          low-quality areas before acting on findings.
        </Alert>
      ) : null}
      {spatial.data?.partial ? (
        <Alert severity="info">
          Map is showing clustered or partial spatial data for performance. Use
          the keyboard review list and page controls for the complete result set.
        </Alert>
      ) : null}
      {spatialLayers.data?.layers.find((item) => item.layer === layer && item.status !== "ready") ? (
        <Alert severity="warning">
          This layer is {spatialLayers.data.layers.find((item) => item.layer === layer)?.status};
          displayed data may be stale or incomplete.
        </Alert>
      ) : null}
      <HealthLayerSwitcher
        layer={layer}
        onLayerChange={onLayerChange}
        confidence={threshold}
        onConfidenceChange={onThresholdChange}
        severity={minSeverity}
        onSeverityChange={onSeverityChange}
      />
      <Button
        size="small"
        variant="text"
        onClick={() => setShowTechnicalDetails((current) => !current)}
        endIcon={showTechnicalDetails ? <ExpandLessIcon /> : <ExpandMoreIcon />}
        sx={{ alignSelf: "flex-start" }}
      >
        {showTechnicalDetails ? "Hide analysis details" : "Show analysis details"}
      </Button>
      <Collapse in={showTechnicalDetails}>
        <Stack spacing={1}>
          <Typography variant="caption" color="text.secondary" aria-live="polite">
            {String(summary.reasons ?? "").replaceAll("_", " ") ||
              "Quality metrics, coverage, and georeferenced observations are versioned per run."}
          </Typography>
          <RGBProductPanel products={(quality.data?.summary?.rgb_products as Record<string, unknown> | undefined) ?? {}} />
          {quality.data?.summary ? (
            <Typography variant="caption" color="text.secondary">
              Frames: {String(quality.data.summary.frame_count ?? 0)} · blocked:{" "}
              {String(quality.data.summary.blocked_frames ?? 0)} · telemetry:{" "}
              {String(
                (
                  quality.data.summary.telemetry as
                    | Record<string, unknown>
                    | undefined
                )?.status ?? "unknown",
              )}{" "}
              · Page {pageCount} · {totalObservations ?? 0} total
            </Typography>
          ) : null}
        </Stack>
      </Collapse>
    </>
  );
}
