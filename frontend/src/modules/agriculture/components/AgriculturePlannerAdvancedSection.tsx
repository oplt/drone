import {
  Accordion,
  AccordionDetails,
  AccordionSummary,
  Stack,
  TextField,
} from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import type { AgriculturePlannerValues } from "./AgriculturePlannerForm";

export function AgriculturePlannerAdvancedSection({
  values,
  onChange,
}: {
  values: AgriculturePlannerValues;
  onChange: (patch: Partial<AgriculturePlannerValues>) => void;
}) {
  return (
    <Accordion>
      <AccordionSummary expandIcon={<ExpandMoreIcon />}>
        Advanced coordinates and route limits
      </AccordionSummary>
      <AccordionDetails>
        <Stack spacing={1}>
          <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
            <TextField
              label="Take-off [lon, lat]"
              value={values.takeoff}
              onChange={(e) => onChange({ takeoff: e.target.value })}
              placeholder="4.351, 50.850"
            />
            <TextField
              label="Landing [lon, lat]"
              value={values.landing}
              onChange={(e) => onChange({ landing: e.target.value })}
              placeholder="4.351, 50.850"
            />
            <TextField
              label="Max waypoints / segment"
              type="number"
              value={values.maxWaypointsPerSegment}
              onChange={(e) =>
                onChange({ maxWaypointsPerSegment: Number(e.target.value) })
              }
              inputProps={{ min: 2, max: 10000 }}
            />
          </Stack>
          <TextField
            label="Exclusion zones GeoJSON"
            value={JSON.stringify(values.exclusionZones)}
            onChange={(e) => {
              try {
                onChange({
                  exclusionZones: JSON.parse(e.target.value) as Array<
                    Record<string, unknown>
                  >,
                });
              } catch {
                /* retain last valid geometry */
              }
            }}
            helperText="Advanced exact geometry. Draw zones on the map for the normal workflow."
            multiline
            minRows={2}
          />
        </Stack>
      </AccordionDetails>
    </Accordion>
  );
}
