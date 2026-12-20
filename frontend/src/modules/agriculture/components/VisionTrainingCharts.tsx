import {
  Alert,
  Card,
  CardContent,
  Grid,
  Stack,
  Typography,
} from "@mui/material";
import { LineChart } from "@mui/x-charts/LineChart";
import { useVisionTrainingMetrics } from "../hooks/useVisionModels";
import type { TrainingEpochMetric } from "../workflows/vision/visionTypes";

type NumericMetric = keyof Pick<
  TrainingEpochMetric,
  | "train_loss"
  | "val_loss"
  | "precision"
  | "recall"
  | "map50"
  | "map50_95"
  | "epoch_duration_seconds"
  | "gpu_utilization"
  | "gpu_memory_mb"
>;

type SeriesDefinition = { key: NumericMetric; label: string };

function MetricChart({
  title,
  rows,
  definitions,
}: {
  title: string;
  rows: TrainingEpochMetric[];
  definitions: SeriesDefinition[];
}) {
  const available = definitions.filter((definition) =>
    rows.some((row) => row[definition.key] != null),
  );
  return (
    <Card variant="outlined" sx={{ height: "100%" }}>
      <CardContent>
        <Typography variant="subtitle2" gutterBottom>
          {title}
        </Typography>
        {available.length ? (
          <div role="img" aria-label={`${title} by training epoch`}>
            <LineChart
              height={240}
              skipAnimation
              xAxis={[{ data: rows.map((row) => row.epoch), label: "Epoch" }]}
              series={available.map((definition) => ({
                data: rows.map((row) => row[definition.key]),
                label: definition.label,
                connectNulls: false,
                showMark: rows.length <= 50,
              }))}
            />
          </div>
        ) : (
          <Alert severity="info">
            This trainer did not report this series.
          </Alert>
        )}
      </CardContent>
    </Card>
  );
}

export function VisionTrainingCharts({ runId }: { runId: string }) {
  const query = useVisionTrainingMetrics(runId);
  if (query.isLoading)
    return <Alert severity="info">Loading metric history…</Alert>;
  if (query.isError)
    return (
      <Alert severity="warning">
        Metric history is temporarily unavailable.
      </Alert>
    );
  const allRows = query.data?.series ?? [];
  const latestAttempt = Math.max(0, ...allRows.map((row) => row.attempt));
  const rows = allRows.filter((row) => row.attempt === latestAttempt);
  if (!rows.length) {
    return (
      <Alert severity="info">
        Historical charts will appear after the worker completes its first
        epoch.
      </Alert>
    );
  }
  return (
    <Stack spacing={1.5}>
      <Typography variant="h6">Epoch history</Typography>
      <Grid container spacing={2}>
        <Grid size={{ xs: 12, lg: 6 }}>
          <MetricChart
            title="Loss curves"
            rows={rows}
            definitions={[
              { key: "train_loss", label: "Training loss" },
              { key: "val_loss", label: "Validation loss" },
            ]}
          />
        </Grid>
        <Grid size={{ xs: 12, lg: 6 }}>
          <MetricChart
            title="Precision and recall"
            rows={rows}
            definitions={[
              { key: "precision", label: "Precision" },
              { key: "recall", label: "Recall" },
            ]}
          />
        </Grid>
        <Grid size={{ xs: 12, lg: 6 }}>
          <MetricChart
            title="Mean average precision"
            rows={rows}
            definitions={[
              { key: "map50", label: "mAP50" },
              { key: "map50_95", label: "mAP50–95" },
            ]}
          />
        </Grid>
        <Grid size={{ xs: 12, lg: 6 }}>
          <MetricChart
            title="Epoch duration"
            rows={rows}
            definitions={[{ key: "epoch_duration_seconds", label: "Seconds" }]}
          />
        </Grid>
        <Grid size={{ xs: 12 }}>
          <MetricChart
            title="GPU utilization"
            rows={rows}
            definitions={[{ key: "gpu_utilization", label: "Utilization (%)" }]}
          />
        </Grid>
      </Grid>
    </Stack>
  );
}
