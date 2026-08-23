import { Alert, Button, Chip, Divider, Stack, Typography } from "@mui/material";
import type { AgricultureChange } from "../types";
import type { AgricultureFindingProvenance } from "../workflows/review/types";
import { AgricultureProvenanceCitation } from "./AgricultureProvenanceCitation";
import { AgricultureTemporalChangeMap } from "./AgricultureTemporalChangeMap";

export const TREND_COLORS: Record<
  string,
  "error" | "warning" | "success" | "info" | "default"
> = {
  new: "error",
  expanding: "error",
  stable: "info",
  improving: "success",
  resolved: "success",
};

export function AgricultureTemporalChangeList({
  rows,
  selectedId,
  onSelectRow,
  onConfirm,
  onReject,
}: {
  rows: AgricultureChange[];
  selectedId?: string | null;
  onSelectRow: (id: string) => void;
  onConfirm: (observationId: string) => void;
  onReject: (observationId: string) => void;
}) {
  if (!rows.length) {
    return (
      <Alert severity="info">
        Run comparison to see new, expanding, stable, improving, and resolved
        observations.
      </Alert>
    );
  }
  return (
    <>
      <AgricultureTemporalChangeMap changes={rows} selectedId={selectedId} onSelect={onSelectRow} />
      <Divider />
      <Stack
        component="ul"
        aria-label="Temporal change review list"
        spacing={0.75}
        sx={{
          maxHeight: 280,
          overflow: "auto",
          listStyle: "none",
          p: 0,
          m: 0,
        }}
      >
        {rows.map((row) => (
          <Stack
            component="li"
            key={row.id}
            direction={{ xs: "column", sm: "row" }}
            spacing={1}
            alignItems={{ sm: "center" }}
            sx={{
              p: 0.75,
              borderRadius: 1,
              bgcolor: selectedId === row.id ? "action.selected" : "transparent",
            }}
          >
            <Button
              size="small"
              onClick={() => onSelectRow(row.id)}
              aria-label={`Select ${row.observation_type.replaceAll("_", " ")} change`}
              sx={{
                justifyContent: "flex-start",
                textTransform: "none",
                minWidth: 150,
              }}
            >
              {row.observation_type.replaceAll("_", " ")}
            </Button>
            <Chip
              size="small"
              color={TREND_COLORS[row.state] ?? "default"}
              label={row.state}
            />
            <Typography variant="caption" sx={{ flex: 1 }}>
              {row.delta_area_m2 == null
                ? "area unresolved"
                : `${row.delta_area_m2 >= 0 ? "+" : ""}${row.delta_area_m2.toFixed(1)}m²`}{" "}
              · confidence {Math.round(row.confidence * 100)}%
            </Typography>
            <AgricultureProvenanceCitation
              citation={
                row.uncertainty.finding_provenance as
                  | AgricultureFindingProvenance
                  | undefined
              }
            />
            {row.current_observation_id ? (
              <>
                <Button
                  size="small"
                  color="success"
                  onClick={() => onConfirm(row.current_observation_id as string)}
                >
                  Confirm
                </Button>
                <Button
                  size="small"
                  color="error"
                  onClick={() => onReject(row.current_observation_id as string)}
                >
                  Reject
                </Button>
              </>
            ) : null}
          </Stack>
        ))}
      </Stack>
    </>
  );
}
