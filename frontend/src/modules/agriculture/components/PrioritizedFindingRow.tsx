import { Button, Checkbox, Chip, FormControlLabel, Stack, Typography } from "@mui/material";
import type { RankedFinding } from "../types";
import { AgricultureProvenanceCitation } from "./AgricultureProvenanceCitation";

function statusColor(status: RankedFinding["display_status"]) {
  if (status === "shown") return "success" as const;
  if (status === "labeled_low_confidence") return "warning" as const;
  return "default" as const;
}

/** Single ranked-finding row: selection checkbox, summary, and quick review actions. */
export function PrioritizedFindingRow({
  item,
  isSelected,
  isMergeChecked,
  onToggleMerge,
  onReviewOnMap,
  onConfirm,
  onDismiss,
  reviewPending,
}: {
  item: RankedFinding;
  isSelected: boolean;
  isMergeChecked: boolean;
  onToggleMerge: () => void;
  onReviewOnMap: () => void;
  onConfirm: () => void;
  onDismiss: () => void;
  reviewPending: boolean;
}) {
  return (
    <Stack
      direction={{ xs: "column", md: "row" }}
      spacing={1}
      alignItems={{ md: "center" }}
      sx={{
        border: "1px solid",
        borderColor: isSelected ? "primary.main" : "divider",
        borderRadius: 1,
        p: 1,
      }}
    >
      <FormControlLabel
        control={
          <Checkbox
            size="small"
            checked={isMergeChecked}
            onChange={onToggleMerge}
            inputProps={{ "aria-label": `Select finding ${item.rank} for merge` }}
          />
        }
        label={`#${item.rank}`}
      />
      <Chip size="small" label={(item.observation_type || "finding").replaceAll("_", " ")} />
      <Chip size="small" color={statusColor(item.display_status)} label={item.display_status.replaceAll("_", " ")} />
      <Typography variant="caption" sx={{ flex: 1 }}>
        {Math.round(item.severity * 100)}% severity · {Math.round(item.confidence * 100)}% confidence
      </Typography>
      <AgricultureProvenanceCitation citation={item.finding_provenance} variant="operator" />
      <Button
        size="small"
        variant="contained"
        onClick={onReviewOnMap}
        aria-label={`Review on map for finding ${item.rank}`}
      >
        Review on map
      </Button>
      <Button size="small" color="success" disabled={reviewPending} onClick={onConfirm}>
        Confirm
      </Button>
      <Button size="small" color="error" disabled={reviewPending} onClick={onDismiss}>
        Dismiss
      </Button>
    </Stack>
  );
}
