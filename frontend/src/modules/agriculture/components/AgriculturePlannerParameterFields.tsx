import { Alert, MenuItem, Stack, TextField } from "@mui/material";
import type { FormikHandlers } from "formik";
import type { AgricultureMissionProfile } from "../types";
import type { AgriculturePlannerFormValues } from "../../../shared/forms/opsValidation";
import type { AgriculturePlannerValues } from "./AgriculturePlannerForm";

export function AgriculturePlannerParameterFields({
  formValues,
  values,
  profile,
  showError,
  fieldError,
  handleBlur,
  syncNumber,
  isValid,
  onChange,
  onProfileChange,
}: {
  formValues: AgriculturePlannerFormValues;
  values: AgriculturePlannerValues;
  profile: AgricultureMissionProfile;
  showError: (field: keyof AgriculturePlannerFormValues) => boolean;
  fieldError: (field: keyof AgriculturePlannerFormValues) => string | undefined;
  handleBlur: FormikHandlers["handleBlur"];
  syncNumber: (
    field: keyof AgriculturePlannerFormValues,
    raw: string,
    apply: (n: number) => void,
  ) => void;
  isValid: boolean;
  onChange: (patch: Partial<AgriculturePlannerValues>) => void;
  onProfileChange: (patch: Partial<AgricultureMissionProfile>) => void;
}) {
  return (
    <>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
        <TextField
          label="Altitude (m)"
          type="number"
          name="altitude"
          value={formValues.altitude}
          onBlur={handleBlur}
          onChange={(e) =>
            syncNumber("altitude", e.target.value, (n) => onChange({ altitude: n }))
          }
          error={showError("altitude")}
          helperText={fieldError("altitude")}
          inputProps={{ min: 5, max: 120 }}
        />
        <TextField
          label="Row spacing (m)"
          type="number"
          name="rowSpacing"
          value={formValues.rowSpacing}
          onBlur={handleBlur}
          onChange={(e) =>
            syncNumber("rowSpacing", e.target.value, (n) => onChange({ rowSpacing: n }))
          }
          error={showError("rowSpacing")}
          helperText={fieldError("rowSpacing")}
          inputProps={{ min: 1, max: 200 }}
        />
        <TextField
          label="Grid angle (°)"
          type="number"
          name="gridAngle"
          value={formValues.gridAngle}
          onBlur={handleBlur}
          onChange={(e) =>
            syncNumber("gridAngle", e.target.value, (n) => onChange({ gridAngle: n }))
          }
          error={showError("gridAngle")}
          helperText={fieldError("gridAngle")}
          inputProps={{ min: 0, max: 179 }}
        />
        <TextField
          label="Inset (m)"
          type="number"
          name="safetyInset"
          value={formValues.safetyInset}
          onBlur={handleBlur}
          onChange={(e) =>
            syncNumber("safetyInset", e.target.value, (n) => onChange({ safetyInset: n }))
          }
          error={showError("safetyInset")}
          helperText={fieldError("safetyInset")}
          inputProps={{ min: 0, max: 100 }}
        />
      </Stack>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
        <TextField
          label="Front overlap (%)"
          type="number"
          name="front_overlap_pct"
          value={formValues.front_overlap_pct}
          onBlur={handleBlur}
          onChange={(e) =>
            syncNumber("front_overlap_pct", e.target.value, (n) =>
              onProfileChange({ front_overlap_pct: n }),
            )
          }
          error={showError("front_overlap_pct")}
          helperText={fieldError("front_overlap_pct")}
          inputProps={{ min: 50, max: 95 }}
        />
        <TextField
          label="Side overlap (%)"
          type="number"
          name="side_overlap_pct"
          value={formValues.side_overlap_pct}
          onBlur={handleBlur}
          onChange={(e) =>
            syncNumber("side_overlap_pct", e.target.value, (n) =>
              onProfileChange({ side_overlap_pct: n }),
            )
          }
          error={showError("side_overlap_pct")}
          helperText={fieldError("side_overlap_pct")}
          inputProps={{ min: 40, max: 95 }}
        />
        <TextField
          select
          label="Pattern"
          value={values.pattern}
          onChange={(e) =>
            onChange({ pattern: e.target.value as AgriculturePlannerValues["pattern"] })
          }
          sx={{ minWidth: 180 }}
        >
          <MenuItem value="boustrophedon">Serpentine</MenuItem>
          <MenuItem value="crosshatch">Crosshatch</MenuItem>
        </TextField>
        <TextField
          label="Crop"
          value={profile.crop_type ?? ""}
          onChange={(e) => onProfileChange({ crop_type: e.target.value })}
        />
        <TextField
          label="Growth stage"
          value={profile.growth_stage ?? ""}
          onChange={(e) => onProfileChange({ growth_stage: e.target.value })}
        />
      </Stack>
      {!isValid ? (
        <Alert severity="warning">
          Fix altitude and overlap errors before generating a plan.
        </Alert>
      ) : null}
    </>
  );
}
