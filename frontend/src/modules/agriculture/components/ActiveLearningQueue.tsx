import { useMemo, useState } from "react";
import {
  Alert, Box, Button, Card, CardContent, Checkbox, Chip, FormControlLabel,
  Grid, MenuItem, Stack, TextField, Typography,
} from "@mui/material";
import {
  useActiveLearningCandidates, useDismissActiveLearningCandidates,
  useMaterializeActiveLearningCandidates, useVisionDatasets,
  useScoreActiveLearningRun,
} from "../hooks/useVisionModels";
import { resolveVisionMediaUrl, type ActiveLearningFilters } from "../workflows/vision/visionApi";
import type { VisionProject } from "../workflows/vision/visionTypes";

const reasonOptions = [
  "low_confidence", "reviewer_rejection", "relabel_correction", "rare_class",
  "model_disagreement", "high_uncertainty", "visual_novelty", "production_importance",
];

export function ActiveLearningQueue({ projects, currentProjectId }: {
  projects: VisionProject[]; currentProjectId: string;
}) {
  const [filters, setFilters] = useState<ActiveLearningFilters>({ review_state: "pending" });
  const [selected, setSelected] = useState<string[]>([]);
  const [targetProjectId, setTargetProjectId] = useState(currentProjectId);
  const [destination, setDestination] = useState("new");
  const [bulkConfirmed, setBulkConfirmed] = useState(false);
  const [dismissalReason, setDismissalReason] = useState("");
  const [sourceRunId, setSourceRunId] = useState("");
  const queue = useActiveLearningCandidates(filters);
  const datasets = useVisionDatasets(targetProjectId);
  const dismiss = useDismissActiveLearningCandidates();
  const materialize = useMaterializeActiveLearningCandidates();
  const scoreRun = useScoreActiveLearningRun();
  const items = queue.data?.items ?? [];
  const selectedSet = useMemo(() => new Set(selected), [selected]);
  const bulkNeedsConfirmation = selected.length > 1 && !bulkConfirmed;
  const updateFilter = (key: keyof ActiveLearningFilters, value: string) =>
    setFilters((current) => ({ ...current, [key]: value || undefined }));
  const toggle = (id: string) => setSelected((current) =>
    current.includes(id) ? current.filter((item) => item !== id) : [...current, id]);
  const materializeSelection = () => {
    const [mode, id] = destination.split(":");
    materialize.mutate({
      candidate_ids: selected, target_project_id: targetProjectId,
      dataset_id: mode === "draft" ? id : undefined,
      clone_from_dataset_id: mode === "clone" ? id : undefined,
      confirm_bulk: bulkConfirmed,
    });
  };

  return <Stack spacing={2}>
    <Box>
      <Typography variant="h6">Needs labeling from production</Typography>
      <Typography color="text.secondary">Review explainable hard examples and move retained evidence directly into a dataset.</Typography>
    </Box>
    <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
      <TextField size="small" label="Production analysis run ID" value={sourceRunId} onChange={(event) => setSourceRunId(event.target.value)} sx={{ minWidth: 300 }} />
      <Button variant="outlined" disabled={!sourceRunId.trim() || scoreRun.isPending} onClick={() => scoreRun.mutate(sourceRunId.trim())}>Score production run</Button>
    </Stack>
    {scoreRun.data ? <Alert severity="success">Scored {scoreRun.data.scored} observations: {scoreRun.data.created} new, {scoreRun.data.updated} refreshed.</Alert> : null}
    {scoreRun.error ? <Alert severity="error">{scoreRun.error.message}</Alert> : null}
    <Grid container spacing={1.5}>
      <Grid size={{ xs: 12, sm: 6, lg: 3 }}><TextField select fullWidth size="small" label="Reason" value={filters.reason ?? ""} onChange={(event) => updateFilter("reason", event.target.value)}>
        <MenuItem value="">All reasons</MenuItem>
        {reasonOptions.map((reason) => <MenuItem key={reason} value={reason}>{reason.replaceAll("_", " ")}</MenuItem>)}
      </TextField></Grid>
      <Grid size={{ xs: 12, sm: 6, lg: 3 }}><TextField fullWidth size="small" label="Class" value={filters.observation_class ?? ""} onChange={(event) => updateFilter("observation_class", event.target.value)} /></Grid>
      <Grid size={{ xs: 12, sm: 6, lg: 3 }}><TextField fullWidth size="small" label="Model version" value={filters.model_version ?? ""} onChange={(event) => updateFilter("model_version", event.target.value)} /></Grid>
      <Grid size={{ xs: 12, sm: 6, lg: 3 }}><TextField fullWidth size="small" type="number" label="Field ID" value={filters.field_id ?? ""} onChange={(event) => setFilters((current) => ({ ...current, field_id: event.target.value ? Number(event.target.value) : undefined }))} /></Grid>
      <Grid size={{ xs: 12, sm: 6, lg: 3 }}><TextField fullWidth size="small" type="date" label="From" slotProps={{ inputLabel: { shrink: true } }} value={filters.created_from?.slice(0, 10) ?? ""} onChange={(event) => updateFilter("created_from", event.target.value ? `${event.target.value}T00:00:00Z` : "")} /></Grid>
      <Grid size={{ xs: 12, sm: 6, lg: 3 }}><TextField fullWidth size="small" type="date" label="To" slotProps={{ inputLabel: { shrink: true } }} value={filters.created_to?.slice(0, 10) ?? ""} onChange={(event) => updateFilter("created_to", event.target.value ? `${event.target.value}T23:59:59Z` : "")} /></Grid>
    </Grid>
    {queue.isLoading ? <Alert severity="info">Loading production candidates…</Alert> : null}
    {queue.isError ? <Alert severity="error">Candidate queue could not be loaded.</Alert> : null}
    {!queue.isLoading && !items.length ? <Alert severity="info">No candidates match these filters.</Alert> : null}
    <Grid container spacing={2}>
      {items.map((candidate) => <Grid key={candidate.id} size={{ xs: 12, md: 6 }}>
        <Card variant="outlined" sx={{ height: "100%" }}><CardContent><Stack spacing={1.25}>
          <Stack direction="row" justifyContent="space-between" alignItems="center">
            <FormControlLabel control={<Checkbox checked={selectedSet.has(candidate.id)} onChange={() => toggle(candidate.id)} />} label={candidate.observation_class.replaceAll("_", " ")} />
            <Chip color={candidate.score >= 0.6 ? "warning" : "default"} label={`${Math.round(candidate.score * 100)} score`} />
          </Stack>
          {candidate.evidence.preview_url ? <Box component="img" src={resolveVisionMediaUrl(candidate.evidence.preview_url)} alt={`Production evidence for ${candidate.observation_class}`} sx={{ width: "100%", height: 180, objectFit: "contain", bgcolor: "action.hover", borderRadius: 1 }} /> : <Alert severity="warning">Retained preview unavailable</Alert>}
          <Stack direction="row" gap={0.5} flexWrap="wrap">
            {candidate.reasons.map((reason) => <Chip key={reason.code} size="small" title={reason.explanation} label={`${reason.code.replaceAll("_", " ")} +${Math.round(reason.contribution * 100)}`} />)}
          </Stack>
          <Typography variant="caption" color="text.secondary">Model {candidate.model_version} · Run {candidate.source_run_id} · Field {candidate.field_id}{candidate.duplicate_count > 1 ? ` · ${candidate.duplicate_count} duplicate sightings merged` : ""}</Typography>
        </Stack></CardContent></Card>
      </Grid>)}
    </Grid>
    {selected.length ? <Card variant="outlined"><CardContent><Stack spacing={1.5}>
      <Typography variant="subtitle2">Move {selected.length} selected candidate{selected.length === 1 ? "" : "s"}</Typography>
      <Stack direction={{ xs: "column", md: "row" }} spacing={1.5}>
        <TextField select size="small" label="Target project" value={targetProjectId} onChange={(event) => { setTargetProjectId(event.target.value); setDestination("new"); }} sx={{ minWidth: 220 }}>
          {projects.map((project) => <MenuItem key={project.id} value={project.id}>{project.name}</MenuItem>)}
        </TextField>
        <TextField select size="small" label="Dataset destination" value={destination} onChange={(event) => setDestination(event.target.value)} sx={{ minWidth: 260 }}>
          <MenuItem value="new">Create empty dataset vNext</MenuItem>
          {datasets.data?.map((dataset) => dataset.status === "draft"
            ? <MenuItem key={`draft:${dataset.id}`} value={`draft:${dataset.id}`}>Add to draft v{dataset.version}</MenuItem>
            : <MenuItem key={`clone:${dataset.id}`} value={`clone:${dataset.id}`}>Clone locked v{dataset.version} to vNext</MenuItem>)}
        </TextField>
      </Stack>
      {selected.length > 1 ? <FormControlLabel control={<Checkbox checked={bulkConfirmed} onChange={(event) => setBulkConfirmed(event.target.checked)} />} label={`I reviewed this bulk action for ${selected.length} retained examples`} /> : null}
      <Stack direction={{ xs: "column", md: "row" }} spacing={1}>
        <Button variant="contained" disabled={bulkNeedsConfirmation || materialize.isPending} onClick={materializeSelection}>Add to dataset vNext</Button>
        <TextField size="small" label="Dismissal reason" value={dismissalReason} onChange={(event) => setDismissalReason(event.target.value)} sx={{ minWidth: 260 }} />
        <Button color="warning" disabled={dismissalReason.trim().length < 3 || bulkNeedsConfirmation || dismiss.isPending} onClick={() => dismiss.mutate({ candidate_ids: selected, reason: dismissalReason, confirm_bulk: bulkConfirmed })}>Dismiss</Button>
      </Stack>
    </Stack></CardContent></Card> : null}
    {materialize.data ? <Alert severity="success" action={<Button href={materialize.data.labeling_url}>Open labeling</Button>}>Added {materialize.data.added} example(s) to dataset v{materialize.data.dataset_version}; {materialize.data.duplicates} exact duplicate(s) reused.</Alert> : null}
    {materialize.error ? <Alert severity="error">{materialize.error.message}</Alert> : null}
    {dismiss.error ? <Alert severity="error">{dismiss.error.message}</Alert> : null}
  </Stack>;
}
