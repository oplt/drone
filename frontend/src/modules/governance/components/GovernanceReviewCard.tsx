import { useState } from "react";
import {
  Accordion,
  AccordionDetails,
  AccordionSummary,
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Divider,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import ExpandMoreRoundedIcon from "@mui/icons-material/ExpandMoreRounded";
import type { GovernedAction } from "../types";

const riskColor = {
  low: "success",
  medium: "warning",
  high: "error",
  critical: "error",
} as const;

function pretty(value: unknown) {
  return JSON.stringify(value, null, 2);
}

type Props = {
  action: GovernedAction;
  busy?: boolean;
  error?: string | null;
  onReview: (decision: "approve" | "reject", reason: string) => void;
};

/** Shared evidence → recommendation → decision → execution → audit pattern. */
export function GovernanceReviewCard({ action, busy, error, onReview }: Props) {
  const [reason, setReason] = useState("");
  const awaitingReview = action.state === "pending_approval";
  const summary = String(
    action.recommendation.summary ??
      action.recommendation.rationale ??
      action.action_kind,
  );

  return (
    <Card variant="outlined" component="article">
      <CardContent>
        <Stack spacing={2}>
          <Stack direction={{ xs: "column", sm: "row" }} gap={1} alignItems={{ sm: "center" }}>
            <Typography variant="overline">{action.domain.replace("_", " ")}</Typography>
            <Typography variant="h6" sx={{ flex: 1 }}>{action.action_kind}</Typography>
            <Chip size="small" label={action.risk_level} color={riskColor[action.risk_level]} />
            <Chip size="small" variant="outlined" label={action.state.replaceAll("_", " ")} />
          </Stack>

          <Typography>{summary}</Typography>
          <Stack direction="row" gap={1} flexWrap="wrap">
            <Chip size="small" label={`${action.observation_refs.length} observation refs`} />
            <Chip size="small" label={`${action.evidence_refs.length} evidence refs`} />
            <Chip size="small" label={`model ${action.model_version ?? "not recorded"}`} />
          </Stack>

          <Accordion disableGutters elevation={0} variant="outlined">
            <AccordionSummary expandIcon={<ExpandMoreRoundedIcon />}>
              <Typography fontWeight={600}>Evidence and policy snapshot</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <Stack spacing={2}>
                <Box><Typography variant="caption">Verified observations</Typography><Box component="pre" sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", m: 0 }}>{pretty(action.observation_refs)}</Box></Box>
                <Box><Typography variant="caption">Evidence</Typography><Box component="pre" sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", m: 0 }}>{pretty(action.evidence_refs)}</Box></Box>
                <Box><Typography variant="caption">Operational rule</Typography><Box component="pre" sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", m: 0 }}>{pretty(action.operational_rule)}</Box></Box>
                <Box><Typography variant="caption">Uncertainty</Typography><Box component="pre" sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", m: 0 }}>{pretty(action.uncertainty)}</Box></Box>
              </Stack>
            </AccordionDetails>
          </Accordion>

          {awaitingReview && (
            <Stack spacing={1}>
              <TextField
                label="Review reason"
                value={reason}
                onChange={(event) => setReason(event.target.value)}
                minRows={2}
                multiline
                required
                helperText="The reason is written to the immutable review timeline."
              />
              <Stack direction="row" spacing={1}>
                <Button variant="contained" disabled={busy || reason.trim().length < 3} onClick={() => onReview("approve", reason.trim())}>Approve</Button>
                <Button color="error" disabled={busy || reason.trim().length < 3} onClick={() => onReview("reject", reason.trim())}>Reject</Button>
              </Stack>
            </Stack>
          )}
          {error && <Alert severity="error">{error}</Alert>}

          <Divider />
          <Stack spacing={0.75}>
            <Typography variant="subtitle2">Execution</Typography>
            <Typography variant="body2" color="text.secondary">
              {Object.keys(action.execution_result).length
                ? pretty(action.execution_result)
                : "No execution result. Approval never executes an external or physical action by itself."}
            </Typography>
            <Typography variant="subtitle2" sx={{ pt: 1 }}>Audit history</Typography>
            {action.events.map((event) => (
              <Stack key={event.id} direction={{ xs: "column", sm: "row" }} gap={1}>
                <Typography variant="caption" sx={{ minWidth: 150 }}>{new Date(event.created_at).toLocaleString()}</Typography>
                <Typography variant="body2">{event.event_type} · {event.to_state}{event.reason ? ` · ${event.reason}` : ""}</Typography>
              </Stack>
            ))}
          </Stack>
        </Stack>
      </CardContent>
    </Card>
  );
}
