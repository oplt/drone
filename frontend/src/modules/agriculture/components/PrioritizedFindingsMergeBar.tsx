import { Button, MenuItem, TextField } from "@mui/material";
import { useState } from "react";
import { BulkActionBar } from "../../../shared/ui/BulkActionBar";
import type { useMergeAgricultureFindings } from "../hooks";
import type { RankedFinding } from "../types";

/** Bulk merge bar shown once two or more findings are selected. */
export function PrioritizedFindingsMergeBar({
  runId,
  items,
  mergeSelection,
  clearMergeSelection,
  merge,
}: {
  runId: string;
  items: RankedFinding[];
  mergeSelection: string[];
  clearMergeSelection: () => void;
  merge: ReturnType<typeof useMergeAgricultureFindings>;
}) {
  const [primaryId, setPrimaryId] = useState<string>("");

  return (
    <BulkActionBar selectedCount={mergeSelection.length} label="Findings bulk actions">
      <TextField
        select
        size="small"
        label="Merge primary"
        value={primaryId}
        onChange={(event) => setPrimaryId(event.target.value)}
        sx={{ minWidth: 200 }}
      >
        {items
          .filter((item) => mergeSelection.includes(item.observation_id))
          .map((item) => (
            <MenuItem key={item.observation_id} value={item.observation_id}>
              #{item.rank} {item.observation_type}
            </MenuItem>
          ))}
      </TextField>
      <Button
        size="small"
        variant="outlined"
        disabled={!primaryId || mergeSelection.filter((id) => id !== primaryId).length < 1 || merge.isPending}
        onClick={() =>
          merge.mutate({
            runId,
            payload: {
              primary_observation_id: primaryId,
              member_observation_ids: mergeSelection.filter((id) => id !== primaryId),
              reason: "Merged from prioritized findings queue",
            },
          }, {
            onSuccess: () => {
              clearMergeSelection();
              setPrimaryId("");
            },
          })
        }
      >
        Merge selected into primary
      </Button>
    </BulkActionBar>
  );
}
