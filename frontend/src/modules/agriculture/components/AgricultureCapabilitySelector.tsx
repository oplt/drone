import {
  Alert,
  Button,
  Checkbox,
  CircularProgress,
  FormControlLabel,
  Stack,
  Typography,
} from "@mui/material";
import type { AgricultureAnalysisReadiness } from "../types";
import {
  useAgricultureFlight,
  useAgricultureProfile,
  useAgricultureSolutionPacks,
} from "../hooks";
import { capabilitiesInPack } from "../workflows/phase11/types";

export function AgricultureCapabilitySelector({
  readiness,
  selected,
  loading,
  error,
  pending,
  onSelected,
  onRetry,
  onStart,
}: {
  readiness?: AgricultureAnalysisReadiness;
  selected: string[];
  loading: boolean;
  error: boolean;
  pending: boolean;
  onSelected: (selected: string[]) => void;
  onRetry: () => void;
  onStart: () => void;
}) {
  const flight = useAgricultureFlight(readiness?.flight_id ?? null);
  const profile = useAgricultureProfile(flight.data?.field_id ?? null);
  const packs = useAgricultureSolutionPacks();
  const packId = String(profile.data?.metadata?.solution_pack_id ?? "");
  const pack = packs.data?.find((item) => item.id === packId) ?? null;
  const visible = capabilitiesInPack(readiness?.capabilities ?? [], pack);
  return (
    <Stack spacing={1} component="fieldset" sx={{ border: 0, p: 0, m: 0 }}>
      <Typography component="legend" variant="subtitle2">
        Available post-flight analyses
      </Typography>
      {pack ? (
        <Typography variant="caption" color="text.secondary">
          Showing {pack.label}. Other capabilities stay hidden for this field.
        </Typography>
      ) : null}
      {loading ? (
        <CircularProgress size={18} aria-label="Checking analysis readiness" />
      ) : null}
      {error ? (
        <Alert
          severity="warning"
          action={<Button size="small" onClick={onRetry}>Retry</Button>}
        >
          Analysis readiness is unavailable.
        </Alert>
      ) : null}
      {readiness?.capture_prerequisites
        ?.filter((item) => !item.satisfied)
        .map((item) => (
          <Alert key={item.id} severity="info">
            {item.label}: {item.message}
          </Alert>
        ))}
      {visible.map((capability) => (
        <FormControlLabel
          key={capability.id}
          disabled={!capability.available || pending}
          control={
            <Checkbox
              checked={selected.includes(capability.id)}
              onChange={(_, checked) =>
                onSelected(
                  checked
                    ? [...new Set([...selected, capability.id])]
                    : selected.filter((id) => id !== capability.id),
                )
              }
            />
          }
          label={
            <Stack>
              <Typography variant="body2">{capability.label}</Typography>
              <Typography variant="caption" color="text.secondary">
                {capability.available
                  ? capability.description
                  : capability.unavailable_reasons.join(" ")}
              </Typography>
            </Stack>
          }
        />
      ))}
      <Button
        size="small"
        variant="contained"
        onClick={onStart}
        disabled={!selected.length || !readiness?.ready || pending}
      >
        Start selected analyses
      </Button>
    </Stack>
  );
}
