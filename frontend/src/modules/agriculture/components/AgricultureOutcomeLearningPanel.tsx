import { Alert, Button, Chip, Paper, Stack, Typography } from "@mui/material";
import {
  useAgricultureOutcomeLearning,
  useRefreshAgricultureOutcomeLearning,
} from "../workflows/phase11/hooks";

const SIGNAL_COLOR: Record<string, "success" | "error" | "warning" | "info"> = {
  helped: "success",
  not_helped: "error",
  model_error: "warning",
  inconclusive: "info",
};

export function AgricultureOutcomeLearningPanel({ fieldId }: { fieldId: number }) {
  const learning = useAgricultureOutcomeLearning(fieldId);
  const refresh = useRefreshAgricultureOutcomeLearning();
  const data = learning.data;
  return (
    <Paper variant="outlined" sx={{ p: 1.5 }} component="section" aria-labelledby="outcome-learning-heading">
      <Stack spacing={1}>
        <Stack direction="row" justifyContent="space-between" alignItems="center" gap={1}>
          <div>
            <Typography id="outcome-learning-heading" variant="subtitle2">
              Intervention outcome learning
            </Typography>
            <Typography variant="caption" color="text.secondary">
              Measures whether approved actions were followed by improvement. Not causal proof. Never auto-retrains.
            </Typography>
          </div>
          <Button
            size="small"
            onClick={() => refresh.mutate(fieldId)}
            disabled={refresh.isPending}
          >
            Queue model feedback
          </Button>
        </Stack>
        {learning.isError ? <Alert severity="warning">Outcome learning unavailable.</Alert> : null}
        {data ? (
          <>
            <Stack direction="row" gap={0.75} flexWrap="wrap" useFlexGap>
              {Object.entries(data.summary).map(([key, value]) => (
                <Chip key={key} size="small" label={`${key.replaceAll("_", " ")}: ${value}`} />
              ))}
            </Stack>
            {data.rows.map((row) => (
              <Stack key={row.zone_id} direction={{ xs: "column", sm: "row" }} gap={1} alignItems={{ sm: "center" }}>
                <Typography variant="body2" sx={{ flex: 1 }}>{row.name}</Typography>
                <Chip size="small" color={SIGNAL_COLOR[row.signal] ?? "info"} label={row.signal.replaceAll("_", " ")} />
                <Typography variant="caption" color="text.secondary">
                  {row.zone_outcome.replaceAll("_", " ")}
                  {row.action_state ? ` · action ${row.action_state}` : " · no authorized action"}
                </Typography>
              </Stack>
            ))}
            {refresh.data?.feedback.active_learning_candidates.length ? (
              <Alert severity="info">
                Queued {refresh.data.feedback.active_learning_candidates.length} active-learning candidate
                {refresh.data.feedback.active_learning_candidates.length === 1 ? "" : "s"}. Models stay inactive.
              </Alert>
            ) : null}
          </>
        ) : null}
      </Stack>
    </Paper>
  );
}
