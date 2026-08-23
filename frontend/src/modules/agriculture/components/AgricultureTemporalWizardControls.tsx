import { Alert, Button, Chip, MenuItem, Select, Stack, Typography } from "@mui/material";
import type { AgricultureTimelineFlight, ComparableFlight } from "../types";

export function AgricultureTemporalWizardControls({
  wizardStep,
  onWizardStepChange,
  comparisonId,
  comparableRows,
  references,
  activeReferenceFlightId,
  onReferenceChange,
  selectedComparable,
  referenceBlocked,
  onCompare,
  comparePending,
}: {
  wizardStep: number;
  onWizardStepChange: (step: number) => void;
  comparisonId: string | null;
  comparableRows: ComparableFlight[];
  references: AgricultureTimelineFlight[];
  activeReferenceFlightId: string;
  onReferenceChange: (flightId: string) => void;
  selectedComparable: ComparableFlight | undefined;
  referenceBlocked: boolean;
  onCompare: () => void;
  comparePending: boolean;
}) {
  const options = comparableRows.length
    ? comparableRows
    : references.map((flight) => ({
        flight_id: flight.id,
        created_at: flight.created_at,
        status: flight.status,
        comparability: { eligible: true, status: "unknown", score: 0 },
        alignment: {},
      }));
  return (
    <>
      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
        <Chip
          clickable
          color={wizardStep === 0 ? "primary" : "default"}
          label="1. Pick reference"
          onClick={() => onWizardStepChange(0)}
        />
        <Chip
          clickable
          color={wizardStep === 1 ? "primary" : "default"}
          label="2. Compare"
          onClick={() => onWizardStepChange(1)}
          disabled={!comparisonId}
        />
        <Chip
          clickable
          color={wizardStep === 2 ? "primary" : "default"}
          label="3. Review"
          onClick={() => onWizardStepChange(2)}
          disabled={!comparisonId}
        />
      </Stack>
      <Stack
        direction={{ xs: "column", md: "row" }}
        spacing={1}
        alignItems={{ md: "center" }}
      >
        <Typography variant="caption">Reference</Typography>
        <Select
          size="small"
          value={activeReferenceFlightId}
          onChange={(event) => onReferenceChange(event.target.value)}
          inputProps={{ "aria-label": "Reference flight" }}
          sx={{ minWidth: { xs: "100%", md: 220 } }}
        >
          {options.map((flight) => (
            <MenuItem
              key={flight.flight_id}
              value={flight.flight_id}
              disabled={flight.comparability.eligible === false}
            >
              {(flight.created_at ? new Date(flight.created_at).toLocaleDateString() : "—")} ·{" "}
              {flight.flight_id.slice(0, 8)} · score{" "}
              {Number(flight.comparability.score ?? 0).toFixed(2)} ·{" "}
              {flight.comparability.status}
            </MenuItem>
          ))}
        </Select>
        <Button
          size="small"
          variant="contained"
          onClick={onCompare}
          disabled={!activeReferenceFlightId || comparePending || referenceBlocked}
        >
          {comparePending ? "Comparing…" : "Compare flights"}
        </Button>
      </Stack>
      {selectedComparable ? (
        <Stack direction="row" spacing={0.75} flexWrap="wrap" useFlexGap>
          <Chip
            size="small"
            color={selectedComparable.comparability.eligible ? "success" : "warning"}
            label={`Comparability ${selectedComparable.comparability.status} · ${Number(selectedComparable.comparability.score ?? 0).toFixed(2)}`}
          />
          {(selectedComparable.comparability.warnings || []).map((warning) => (
            <Chip key={warning} size="small" variant="outlined" label={warning.replaceAll("_", " ")} />
          ))}
          {(selectedComparable.comparability.blockers || []).map((blocker) => (
            <Chip key={blocker} size="small" color="error" label={blocker.replaceAll("_", " ")} />
          ))}
        </Stack>
      ) : null}
      {wizardStep === 0 ? (
        <Alert severity="info">
          Select a reference flight, then run Compare to continue.
        </Alert>
      ) : null}
      {wizardStep === 1 && !comparisonId ? (
        <Alert severity="info">
          Run Compare flights to generate the change set, then review.
        </Alert>
      ) : null}
    </>
  );
}
