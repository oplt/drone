import {
  Accordion,
  AccordionDetails,
  AccordionSummary,
  Alert,
  Button,
  Slider,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import type { AgricultureChange } from "../types";

export function AgricultureTemporalAnnotationPanel({
  annotationMode,
  onToggleAnnotationMode,
  toggleDisabled,
  selected,
  label,
  onLabelChange,
  severity,
  onSeverityChange,
  geometry,
  onGeometryChange,
  notes,
  onNotesChange,
  onSubmit,
  submitting,
  submitError,
}: {
  annotationMode: boolean;
  onToggleAnnotationMode: () => void;
  toggleDisabled: boolean;
  selected: AgricultureChange | null;
  label: string;
  onLabelChange: (value: string) => void;
  severity: number;
  onSeverityChange: (value: number) => void;
  geometry: string;
  onGeometryChange: (value: string) => void;
  notes: string;
  onNotesChange: (value: string) => void;
  onSubmit: () => void;
  submitting: boolean;
  submitError: boolean;
}) {
  return (
    <Stack spacing={1}>
      <Button
        size="small"
        variant={annotationMode ? "contained" : "outlined"}
        onClick={onToggleAnnotationMode}
        disabled={toggleDisabled}
      >
        {annotationMode ? "Close annotation mode" : "Open annotation mode"}
      </Button>
      {annotationMode && selected ? (
        <Stack
          spacing={1}
          sx={{
            p: 1,
            border: "1px solid",
            borderColor: "divider",
            borderRadius: 1,
          }}
        >
          <TextField
            size="small"
            label="Class / label"
            value={label}
            onChange={(event) => onLabelChange(event.target.value)}
          />
          <Stack direction="row" spacing={1} alignItems="center">
            <Typography variant="caption">Severity</Typography>
            <Slider
              size="small"
              value={severity}
              min={0}
              max={1}
              step={0.05}
              onChange={(_, value) => onSeverityChange(value as number)}
              sx={{ maxWidth: 180 }}
              aria-label="Annotation severity"
            />
          </Stack>
          <Alert severity="info">
            Prefer map selection of the observation footprint. Raw geometry
            editing is optional for specialists.
          </Alert>
          <Accordion disableGutters>
            <AccordionSummary expandIcon={<ExpandMoreIcon />}>
              <Typography variant="caption">
                Advanced: polygon GeoJSON
              </Typography>
            </AccordionSummary>
            <AccordionDetails>
              <TextField
                size="small"
                label="Polygon GeoJSON"
                multiline
                minRows={3}
                fullWidth
                value={geometry}
                onChange={(event) => onGeometryChange(event.target.value)}
              />
            </AccordionDetails>
          </Accordion>
          <TextField
            size="small"
            label="Notes"
            value={notes}
            onChange={(event) => onNotesChange(event.target.value)}
          />
          <Button
            size="small"
            variant="contained"
            onClick={onSubmit}
            disabled={submitting}
          >
            {submitting ? "Saving…" : "Submit annotation"}
          </Button>
          {submitError ? (
            <Alert severity="error">
              Annotation save failed; draft remains editable.
            </Alert>
          ) : null}
        </Stack>
      ) : null}
    </Stack>
  );
}
