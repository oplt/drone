import { useState } from "react";
import { Check } from "@mui/icons-material";
import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Stack,
  Checkbox,
  FormControlLabel,
  TextField,
  Typography,
} from "@mui/material";
import { metricSummary, percent } from "../workflows/vision/evaluationDisplay";
import type {
  ModelEvaluation,
  ReleaseGate,
  VisionModelVersion,
} from "../workflows/vision/visionTypes";

export function EvaluationDeployDialog({
  open,
  version,
  evaluation,
  currentProduction,
  pending,
  close,
  confirm,
  gate,
}: {
  open: boolean;
  version: VisionModelVersion;
  evaluation: ModelEvaluation;
  currentProduction?: VisionModelVersion;
  pending: boolean;
  close: () => void;
  confirm: (override: boolean, reason?: string) => void;
  gate?: ReleaseGate;
}) {
  const [override, setOverride] = useState(false);
  const [reason, setReason] = useState("");
  const resetAndClose = () => {
    setOverride(false);
    setReason("");
    close();
  };
  const blocked = gate ? !gate.eligible : true;
  return (
    <Dialog open={open} onClose={resetAndClose} maxWidth="sm" fullWidth>
      <DialogTitle>
        Deploy {version.name} v{version.version}?
      </DialogTitle>
      <DialogContent>
        <Stack spacing={2} mt={1}>
          {currentProduction ? (
            <Alert severity="warning">
              This replaces production v{currentProduction.version}. Its weights
              and metrics remain available.
            </Alert>
          ) : (
            <Alert severity="info">
              This will become the first production version.
            </Alert>
          )}
          <Typography>
            Candidate mAP50:{" "}
            <strong>{percent(evaluation.summary.map50)}</strong>
          </Typography>
          {currentProduction ? (
            <Typography>
              Current production mAP50:{" "}
              <strong>{percent(metricSummary(currentProduction).map50)}</strong>
            </Typography>
          ) : null}
          {blocked ? (
            <Alert severity="error">
              {gate?.failed_reasons.join(" · ") ||
                "Release gate is unavailable."}
            </Alert>
          ) : (
            <Alert severity="success">All release checks passed.</Alert>
          )}
          {blocked ? (
            <>
              <FormControlLabel
                control={
                  <Checkbox
                    checked={override}
                    onChange={(event) => setOverride(event.target.checked)}
                  />
                }
                label="Use an authorized policy override"
              />
              {override ? (
                <TextField
                  required
                  multiline
                  minRows={2}
                  label="Override reason"
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                />
              ) : null}
            </>
          ) : null}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={resetAndClose}>Cancel</Button>
        <Button
          variant="contained"
          startIcon={<Check />}
          disabled={
            pending || (blocked && (!override || reason.trim().length < 3))
          }
          onClick={() => {
            confirm(override, override ? reason.trim() : undefined);
            setOverride(false);
            setReason("");
          }}
        >
          Confirm deployment
        </Button>
      </DialogActions>
    </Dialog>
  );
}
