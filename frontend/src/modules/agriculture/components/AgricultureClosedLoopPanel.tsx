import { Alert, Button, Chip, Paper, Stack, Typography } from "@mui/material";
import {
  useAgricultureClosedLoop,
  useExecuteAgricultureClosedLoop,
} from "../workflows/phase11/hooks";

export function AgricultureClosedLoopPanel({ fieldId }: { fieldId: number }) {
  const loop = useAgricultureClosedLoop(fieldId);
  const execute = useExecuteAgricultureClosedLoop();
  const data = loop.data;
  return (
    <Paper variant="outlined" sx={{ p: 1.5 }} component="section" aria-labelledby="closed-loop-heading">
      <Stack spacing={1}>
        <div>
          <Typography id="closed-loop-heading" variant="subtitle2">
            Governed closed-loop
          </Typography>
          <Typography variant="caption" color="text.secondary">
            Observation → verified finding → proposal → approval → digital record → outcome → learning.
            Physical actuation is never executed here.
          </Typography>
        </div>
        {loop.isError ? <Alert severity="warning">Closed-loop status unavailable.</Alert> : null}
        {data ? (
          <>
            <Stack direction="row" gap={0.75} flexWrap="wrap" useFlexGap>
              {data.stages.map((stage) => (
                <Chip
                  key={stage.id}
                  size="small"
                  variant={stage.status === "ready" ? "filled" : "outlined"}
                  label={`${stage.id.replaceAll("_", " ")}: ${stage.status}`}
                />
              ))}
            </Stack>
            <Alert severity="info">
              Fail-safe: digital authorization only. Drone commands and sprayers stay policy-blocked.
            </Alert>
            {data.proposals.map((proposal) => (
              <Stack key={proposal.id} direction={{ xs: "column", sm: "row" }} gap={1} alignItems={{ sm: "center" }}>
                <Typography variant="body2" sx={{ flex: 1 }}>
                  {proposal.action_kind.replaceAll("_", " ").replaceAll(".", " / ")}
                </Typography>
                <Chip size="small" label={proposal.state.replaceAll("_", " ")} />
                <Button
                  size="small"
                  disabled={!proposal.execution_allowed || execute.isPending}
                  onClick={() => execute.mutate(proposal.id)}
                >
                  Record digital execution
                </Button>
              </Stack>
            ))}
          </>
        ) : null}
      </Stack>
    </Paper>
  );
}
