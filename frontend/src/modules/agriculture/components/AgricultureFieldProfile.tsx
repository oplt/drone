import {
  Button,
  Card,
  CardContent,
  Grid,
  MenuItem,
  TextField,
  Typography,
} from "@mui/material";
import { useState } from "react";
import {
  useAssignAgricultureSolutionPack,
  useAgricultureSolutionPacks,
  usePatchAgricultureProfile,
} from "../hooks";
import type { AgricultureFieldProfile as FieldProfile } from "../types";

export function AgricultureFieldProfile({
  fieldId,
  value,
}: {
  fieldId: number;
  value: FieldProfile;
}) {
  const [draft, setDraft] = useState({
    crop_type: value.crop_type ?? "",
    variety: value.variety ?? "",
    season: value.season ?? "",
    planting_date: value.planting_date ?? "",
    growth_stage: value.growth_stage ?? "",
    row_direction_deg:
      value.row_direction_deg == null ? "" : String(value.row_direction_deg),
    expected_row_spacing_m:
      value.expected_row_spacing_m == null
        ? ""
        : String(value.expected_row_spacing_m),
    expected_plant_spacing_m:
      value.expected_plant_spacing_m == null
        ? ""
        : String(value.expected_plant_spacing_m),
    stand_gap_multiplier: String(value.stand_gap_multiplier ?? 1.75),
    weed_density_cell_m: String(value.weed_density_cell_m ?? 10),
    weed_hotspot_percentile: String(value.weed_hotspot_percentile ?? 0.8),
    soil_type: value.soil_type ?? "",
    irrigation_method: value.irrigation_method ?? "",
    management_zone: value.management_zone ?? "",
    timezone: value.timezone,
    notes: value.notes ?? "",
  });
  const save = usePatchAgricultureProfile();
  const packs = useAgricultureSolutionPacks();
  const assignPack = useAssignAgricultureSolutionPack();
  const packId = String(value.metadata?.solution_pack_id ?? "");
  const set = (key: keyof typeof draft, next: string) =>
    setDraft((current) => ({ ...current, [key]: next }));
  return (
    <Card
      component="section"
      aria-labelledby="agriculture-field-profile-heading"
      variant="outlined"
    >
      <CardContent>
        <Typography id="agriculture-field-profile-heading" variant="h6">
          Agriculture field profile
        </Typography>
        <TextField
          select
          size="small"
          fullWidth
          sx={{ mt: 1.5 }}
          label="Solution pack"
          value={packId}
          onChange={(event) =>
            assignPack.mutate({
              fieldId,
              packId: event.target.value || null,
            })
          }
          disabled={assignPack.isPending}
        >
          <MenuItem value="">All capabilities</MenuItem>
          {(packs.data ?? []).map((pack) => (
            <MenuItem key={pack.id} value={pack.id}>
              {pack.label}
            </MenuItem>
          ))}
        </TextField>
        <Grid container spacing={1.5} sx={{ mt: 0.5 }}>
          {(
            [
              ["crop_type", "Crop"],
              ["variety", "Variety"],
              ["season", "Season"],
              ["planting_date", "Planting date"],
              ["growth_stage", "Growth stage"],
              ["row_direction_deg", "Row direction (°)"],
              ["expected_row_spacing_m", "Row spacing (m)"],
              ["expected_plant_spacing_m", "Plant spacing (m)"],
              ["stand_gap_multiplier", "Gap threshold (× spacing)"],
              ["weed_density_cell_m", "Weed grid cell (m)"],
              ["weed_hotspot_percentile", "Weed hotspot percentile"],
              ["soil_type", "Soil type"],
              ["irrigation_method", "Irrigation"],
              ["management_zone", "Management zone"],
              ["timezone", "Timezone"],
            ] as Array<[keyof typeof draft, string]>
          ).map(([key, label]) => (
            <Grid key={key} size={{ xs: 12, sm: 6, md: 4 }}>
              <TextField
                size="small"
                fullWidth
                label={label}
                type={key === "planting_date" ? "date" : "text"}
                slotProps={
                  key === "planting_date"
                    ? { inputLabel: { shrink: true } }
                    : undefined
                }
                value={draft[key]}
                onChange={(event) => set(key, event.target.value)}
              />
            </Grid>
          ))}
        </Grid>
        <TextField
          size="small"
          fullWidth
          multiline
          minRows={2}
          sx={{ mt: 1.5 }}
          label="Agronomist notes"
          value={draft.notes}
          onChange={(event) => set("notes", event.target.value)}
        />
        <Button
          sx={{ mt: 1.5, minHeight: 44 }}
          variant="contained"
          onClick={() =>
            save.mutate({
              fieldId,
              payload: {
                ...draft,
                planting_date: draft.planting_date || null,
                row_direction_deg: draft.row_direction_deg
                  ? Number(draft.row_direction_deg)
                  : null,
                expected_row_spacing_m: draft.expected_row_spacing_m
                  ? Number(draft.expected_row_spacing_m)
                  : null,
                expected_plant_spacing_m: draft.expected_plant_spacing_m
                  ? Number(draft.expected_plant_spacing_m)
                  : null,
                stand_gap_multiplier: Number(draft.stand_gap_multiplier),
                weed_density_cell_m: Number(draft.weed_density_cell_m),
                weed_hotspot_percentile: Number(draft.weed_hotspot_percentile),
              },
            })
          }
          disabled={save.isPending}
        >
          {save.isPending ? "Saving…" : "Save field profile"}
        </Button>
      </CardContent>
    </Card>
  );
}
