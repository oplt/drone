import { useState } from "react";
import {
  Alert,
  Button,
  Card,
  CardContent,
  Checkbox,
  Chip,
  FormControlLabel,
  Grid,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { BarChart } from "@mui/x-charts/BarChart";
import {
  useModelDriftFeedback,
  useModelReleaseGate,
  useReviewModelRelease,
} from "../hooks/useVisionModels";
import type { VisionModelVersion } from "../workflows/vision/visionTypes";
import { percent } from "../workflows/vision/evaluationDisplay";

function DistributionChart({
  title,
  values,
}: {
  title: string;
  values: Array<{ label: string; count: number }>;
}) {
  if (!values.length)
    return <Alert severity="info">No {title.toLowerCase()} data yet.</Alert>;
  return (
    <div role="img" aria-label={`${title} distribution`}>
      <Typography variant="subtitle2">{title}</Typography>
      <BarChart
        height={230}
        skipAnimation
        xAxis={[{ scaleType: "band", data: values.map((item) => item.label) }]}
        series={[
          { data: values.map((item) => item.count), label: "Observations" },
        ]}
      />
    </div>
  );
}

export function VisionReleaseGovernancePanel({
  version,
}: {
  version: VisionModelVersion;
}) {
  const gate = useModelReleaseGate(version.id);
  const drift = useModelDriftFeedback(version.id);
  const review = useReviewModelRelease();
  const [approved, setApproved] = useState(false);
  const [leakageReviewed, setLeakageReviewed] = useState(false);
  const [note, setNote] = useState("");
  const feedback = drift.data;
  return (
    <Stack spacing={2}>
      <Card variant="outlined">
        <CardContent>
          <Stack spacing={1.5}>
            <Stack
              direction="row"
              justifyContent="space-between"
              alignItems="center"
            >
              <Typography variant="h6">Release gate</Typography>
              <Chip
                color={gate.data?.eligible ? "success" : "warning"}
                label={gate.data?.eligible ? "Deployment allowed" : "Blocked"}
              />
            </Stack>
            {gate.isError ? (
              <Alert severity="error">
                Release policy could not be evaluated.
              </Alert>
            ) : null}
            <Grid container spacing={1}>
              {gate.data?.checks.map((check) => (
                <Grid key={check.code} size={{ xs: 12, md: 6 }}>
                  <Alert severity={check.passed ? "success" : "error"}>
                    {check.explanation}
                  </Alert>
                </Grid>
              ))}
            </Grid>
            <Typography variant="subtitle2">Reviewer decision</Typography>
            <Stack
              direction={{ xs: "column", md: "row" }}
              spacing={1}
              alignItems={{ md: "center" }}
            >
              <FormControlLabel
                control={
                  <Checkbox
                    checked={approved}
                    onChange={(event) => setApproved(event.target.checked)}
                  />
                }
                label="Approve candidate"
              />
              <FormControlLabel
                control={
                  <Checkbox
                    checked={leakageReviewed}
                    onChange={(event) =>
                      setLeakageReviewed(event.target.checked)
                    }
                  />
                }
                label="Leakage report reviewed"
              />
              <TextField
                size="small"
                label="Review rationale"
                value={note}
                onChange={(event) => setNote(event.target.value)}
                sx={{ flex: 1 }}
              />
              <Button
                variant="outlined"
                disabled={note.trim().length < 3 || review.isPending}
                onClick={() =>
                  review.mutate({
                    versionId: version.id,
                    approved,
                    leakage_reviewed: leakageReviewed,
                    note,
                  })
                }
              >
                Record review
              </Button>
            </Stack>
            {gate.data?.reviewer ? (
              <Typography variant="caption" color="text.secondary">
                Latest decision:{" "}
                {gate.data.reviewer.approved ? "approved" : "not approved"} ·{" "}
                {gate.data.reviewer.note}
              </Typography>
            ) : null}
            {review.error ? (
              <Alert severity="error">{review.error.message}</Alert>
            ) : null}
          </Stack>
        </CardContent>
      </Card>
      <Card variant="outlined">
        <CardContent>
          <Stack spacing={2}>
            <Typography variant="h6">Production feedback and drift</Typography>
            {!feedback?.observation_count ? (
              <Alert severity="info">
                No production observations are linked to this model version yet.
              </Alert>
            ) : null}
            {feedback ? (
              <Grid container spacing={1.5}>
                {[
                  ["Confirmation", feedback.confirmation_rate],
                  ["Rejection", feedback.rejection_rate],
                  ["Relabel", feedback.relabel_rate],
                  ["Candidate rate", feedback.active_learning_candidate_rate],
                ].map(([label, value]) => (
                  <Grid key={String(label)} size={{ xs: 6, md: 3 }}>
                    <Card variant="outlined">
                      <CardContent>
                        <Typography variant="overline">{label}</Typography>
                        <Typography variant="h5">
                          {percent(value as number | null)}
                        </Typography>
                      </CardContent>
                    </Card>
                  </Grid>
                ))}
                <Grid size={{ xs: 12, lg: 6 }}>
                  <DistributionChart
                    title="Confidence"
                    values={feedback.confidence_distribution}
                  />
                </Grid>
                <Grid size={{ xs: 12, lg: 6 }}>
                  <DistributionChart
                    title="Class"
                    values={feedback.class_distribution}
                  />
                </Grid>
                <Grid size={{ xs: 12 }}>
                  <Stack direction="row" gap={0.5} flexWrap="wrap">
                    {[
                      ...feedback.field_distribution.map(
                        (item) => `Field ${item.label}: ${item.count}`,
                      ),
                      ...feedback.crop_distribution.map(
                        (item) => `Crop ${item.label}: ${item.count}`,
                      ),
                      ...feedback.environment_distribution.map(
                        (item) => `Environment ${item.label}: ${item.count}`,
                      ),
                    ].map((label) => (
                      <Chip key={label} size="small" label={label} />
                    ))}
                  </Stack>
                </Grid>
              </Grid>
            ) : null}
          </Stack>
        </CardContent>
      </Card>
    </Stack>
  );
}
