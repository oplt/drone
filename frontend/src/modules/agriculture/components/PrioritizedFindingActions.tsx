import { Button, MenuItem, Stack, TextField, Typography } from "@mui/material";
import { useState } from "react";
import type {
  useCreateAgricultureFieldOutcome,
  useSplitAgricultureFinding,
} from "../hooks";
import { OUTCOME_OPTIONS } from "../workflows/review/findingAdapters";
import type { RankedFinding } from "../types";

/** Actions for the currently selected finding: record outcome, split, or open the review drawer. */
export function PrioritizedFindingActions({
  runId,
  selected,
  mergeSelection,
  outcome,
  split,
  onReviewOnMap,
}: {
  runId: string;
  selected: RankedFinding;
  mergeSelection: string[];
  outcome: ReturnType<typeof useCreateAgricultureFieldOutcome>;
  split: ReturnType<typeof useSplitAgricultureFinding>;
  onReviewOnMap: () => void;
}) {
  const [outcomeStatus, setOutcomeStatus] = useState<(typeof OUTCOME_OPTIONS)[number]>("confirmed_present");
  const [outcomeNotes, setOutcomeNotes] = useState("");

  return (
    <Stack spacing={1} sx={{ borderTop: "1px solid", borderColor: "divider", pt: 1 }}>
      <Typography variant="subtitle2">Selected finding #{selected.rank}</Typography>
      <Typography variant="caption" color="text.secondary">
        {(selected.observation_type || "finding").replaceAll("_", " ")} · review evidence on the map before recording an outcome
      </Typography>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={1} flexWrap="wrap" useFlexGap>
        <TextField
          select
          size="small"
          label="Field outcome"
          value={outcomeStatus}
          onChange={(event) => setOutcomeStatus(event.target.value as (typeof OUTCOME_OPTIONS)[number])}
          sx={{ minWidth: 180 }}
        >
          {OUTCOME_OPTIONS.map((option) => (
            <MenuItem key={option} value={option}>
              {option.replaceAll("_", " ")}
            </MenuItem>
          ))}
        </TextField>
        <TextField
          size="small"
          label="Outcome notes"
          value={outcomeNotes}
          onChange={(event) => setOutcomeNotes(event.target.value)}
          sx={{ flex: 1 }}
        />
        <Button
          size="small"
          variant="outlined"
          disabled={outcome.isPending}
          onClick={() =>
            outcome.mutate({
              runId,
              payload: {
                observation_id: selected.observation_id,
                outcome_status: outcomeStatus,
                notes: outcomeNotes || undefined,
              },
            })
          }
        >
          Record outcome
        </Button>
        <Button
          size="small"
          variant="outlined"
          disabled={
            mergeSelection.length < 2 ||
            !mergeSelection.includes(selected.observation_id) ||
            split.isPending
          }
          onClick={() => {
            const evidence = (selected.evidence_ids || []).map(String);
            const mid = Math.max(1, Math.ceil(evidence.length / 2));
            split.mutate({
              runId,
              observationId: selected.observation_id,
              payload: {
                parts: [
                  {
                    geometry_geojson: selected.geometry_geojson,
                    evidence_ids: evidence.slice(0, mid),
                    severity: selected.severity,
                    confidence: selected.confidence,
                    area_m2: selected.area_m2 ?? undefined,
                  },
                  {
                    geometry_geojson: selected.geometry_geojson,
                    evidence_ids: evidence.slice(mid),
                    severity: selected.severity,
                    confidence: selected.confidence,
                    area_m2: selected.area_m2 ?? undefined,
                  },
                ],
                reason: "Split from prioritized findings queue",
              },
            });
          }}
        >
          Split finding
        </Button>
        <Button size="small" variant="contained" onClick={onReviewOnMap}>
          Review on map
        </Button>
      </Stack>
    </Stack>
  );
}
