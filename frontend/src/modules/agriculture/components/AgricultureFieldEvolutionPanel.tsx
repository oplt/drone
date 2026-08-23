import { Alert, Chip, Paper, Stack, Typography } from "@mui/material";
import { useAgricultureFieldEvolution } from "../hooks";
import type { FieldEvolutionFamily, FieldInterventionOutcome } from "../types";

const STATE_COLOR: Record<
  string,
  "error" | "warning" | "success" | "info" | "default"
> = {
  expanding: "error",
  shrinking: "success",
  newly_appearing: "error",
  resolving: "success",
  persisting: "warning",
  insufficient_data: "default",
};

const OUTCOME_COLOR: Record<
  string,
  "error" | "warning" | "success" | "info" | "default"
> = {
  improved: "success",
  worsened: "error",
  unchanged: "info",
  insufficient_followup: "warning",
  incomparable: "warning",
};

function seriesLabel(family: FieldEvolutionFamily): string {
  if (!family.series.length) return "no comparable captures";
  return family.series.map((point) => `${point.area_m2.toFixed(1)}`).join(" → ") + " m²";
}

function FamilyCard({ family }: { family: FieldEvolutionFamily }) {
  const runId =
    typeof family.provenance.source_runs === "object" &&
    family.provenance.source_runs &&
    "current" in family.provenance.source_runs
      ? String(
          (family.provenance.source_runs as { current?: string }).current ?? "",
        )
      : "";
  return (
    <Paper variant="outlined" sx={{ p: 1.25, height: "100%" }}>
      <Stack spacing={0.75}>
        <Stack direction="row" justifyContent="space-between" spacing={1}>
          <Typography variant="subtitle2">{family.label}</Typography>
          <Chip
            size="small"
            color={STATE_COLOR[family.state] ?? "default"}
            label={family.state.replaceAll("_", " ")}
          />
        </Stack>
        <Typography variant="body2">{family.narrative}</Typography>
        <Typography variant="caption" color="text.secondary">
          {seriesLabel(family)} · confidence {Math.round(family.confidence * 100)}%
        </Typography>
        {runId ? (
          <Typography variant="caption" color="text.secondary">
            Source run {runId}
            {family.provenance.comparison_id
              ? ` · comparison ${String(family.provenance.comparison_id)}`
              : ""}
          </Typography>
        ) : null}
      </Stack>
    </Paper>
  );
}

function OutcomeRow({ outcome }: { outcome: FieldInterventionOutcome }) {
  return (
    <Stack direction={{ xs: "column", sm: "row" }} spacing={1} alignItems={{ sm: "center" }}>
      <Typography variant="body2" sx={{ flex: 1 }}>
        {outcome.name}
      </Typography>
      <Chip
        size="small"
        color={OUTCOME_COLOR[outcome.outcome] ?? "default"}
        label={outcome.outcome.replaceAll("_", " ")}
      />
      <Typography variant="caption" color="text.secondary">
        {outcome.after_area_m2 == null
          ? `${outcome.before_area_m2.toFixed(1)} m² before`
          : `${outcome.before_area_m2.toFixed(1)} → ${outcome.after_area_m2.toFixed(1)} m²`}
      </Typography>
    </Stack>
  );
}

export function AgricultureFieldEvolutionPanel({ fieldId }: { fieldId: number }) {
  const evolution = useAgricultureFieldEvolution(fieldId);
  const data = evolution.data;
  const crop = data?.crop_context;
  return (
    <Paper variant="outlined" sx={{ p: 1.5 }} component="section" aria-labelledby="field-evolution-heading">
      <Stack spacing={1.25}>
        <div>
          <Typography id="field-evolution-heading" variant="subtitle2">
            Field evolution
          </Typography>
          <Typography variant="caption" color="text.secondary">
            Comparable captures only. Candidate change, not an agronomic diagnosis.
          </Typography>
        </div>
        {evolution.isLoading ? (
          <Typography variant="caption">Loading field evolution…</Typography>
        ) : null}
        {evolution.isError ? (
          <Alert severity="warning">Field evolution unavailable. Retry after analysis completes.</Alert>
        ) : null}
        {data ? (
          <>
            <Stack direction="row" spacing={0.75} flexWrap="wrap" useFlexGap>
              {crop?.crop_type ? <Chip size="small" label={crop.crop_type} /> : null}
              {crop?.growth_stage ? <Chip size="small" variant="outlined" label={crop.growth_stage} /> : null}
              {crop?.season ? <Chip size="small" variant="outlined" label={crop.season} /> : null}
              <Chip size="small" variant="outlined" label={`${data.comparable_flight_count} comparable flights`} />
              <Chip size="small" variant="outlined" label={data.methodology_version} />
            </Stack>
            {!crop?.complete ? (
              <Alert severity="info">Crop type is unspecified, so family context is incomplete.</Alert>
            ) : null}
            {data.gaps.length ? (
              <Alert severity="warning">
                {data.gaps.length} incomparable pair{data.gaps.length === 1 ? "" : "s"} excluded from exact change
                {data.gaps[0]?.blockers?.length
                  ? ` (${data.gaps[0].blockers.join(", ").replaceAll("_", " ")})`
                  : ""}
                .
              </Alert>
            ) : null}
            {data.comparable_flight_count < 2 ? (
              <Alert severity="info">A second quality-approved comparable flight is required for field evolution.</Alert>
            ) : (
              <Stack spacing={1}>
                {data.families.map((family) => (
                  <FamilyCard key={family.family} family={family} />
                ))}
              </Stack>
            )}
            {data.intervention_outcomes.length ? (
              <Stack spacing={0.75}>
                <Typography variant="caption" color="text.secondary">
                  Approved intervention follow-up
                </Typography>
                {data.intervention_outcomes.map((outcome) => (
                  <OutcomeRow key={outcome.zone_id} outcome={outcome} />
                ))}
              </Stack>
            ) : null}
          </>
        ) : null}
      </Stack>
    </Paper>
  );
}
