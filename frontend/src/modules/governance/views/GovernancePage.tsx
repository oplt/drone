import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Alert,
  Box,
  Chip,
  CircularProgress,
  FormControl,
  InputLabel,
  MenuItem,
  Paper,
  Select,
  Stack,
  Tab,
  Tabs,
  Typography,
} from "@mui/material";
import { fetchEvaluationDatasets, fetchGovernedActions, reviewGovernedAction } from "../api";
import { GovernanceReviewCard } from "../components/GovernanceReviewCard";
import type { GovernedAction } from "../types";

export default function GovernancePage() {
  const [tab, setTab] = useState(0);
  const [domain, setDomain] = useState("");
  const [state, setState] = useState("pending_approval");
  const queryClient = useQueryClient();
  const actions = useQuery({
    queryKey: ["governed-actions", domain, state],
    queryFn: () => fetchGovernedActions({ domain: domain || undefined, state: state || undefined }),
    enabled: tab === 0,
  });
  const evaluations = useQuery({
    queryKey: ["agent-evaluation-datasets"],
    queryFn: fetchEvaluationDatasets,
    enabled: tab === 1,
  });
  const review = useMutation({
    mutationFn: ({ action, decision, reason }: { action: GovernedAction; decision: "approve" | "reject"; reason: string }) =>
      reviewGovernedAction(action, decision, reason),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["governed-actions"] }),
  });

  return (
    <Stack spacing={3} sx={{ width: "100%", maxWidth: 1280, mx: "auto", pb: 4 }}>
      <Box>
        <Typography variant="overline" color="primary">Verified action control plane</Typography>
        <Typography variant="h4">Governance queue</Typography>
        <Typography color="text.secondary">Review evidence-grounded recommendations before tools, exports, plans, or physical commands can execute.</Typography>
      </Box>
      <Paper variant="outlined">
        <Tabs value={tab} onChange={(_, value: number) => setTab(value)} aria-label="Governance workflows">
          <Tab label="Action reviews" />
          <Tab label="Agent evaluations" />
        </Tabs>
      </Paper>

      {tab === 0 && (
        <Stack spacing={2}>
          <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
            <FormControl size="small" sx={{ minWidth: 180 }}><InputLabel>Domain</InputLabel><Select label="Domain" value={domain} onChange={(event) => setDomain(event.target.value)}><MenuItem value="">All domains</MenuItem><MenuItem value="agriculture">Agriculture</MenuItem><MenuItem value="property_patrol">Property patrol</MenuItem><MenuItem value="warehouse">Warehouse</MenuItem><MenuItem value="agent">Agent tools</MenuItem></Select></FormControl>
            <FormControl size="small" sx={{ minWidth: 180 }}><InputLabel>Status</InputLabel><Select label="Status" value={state} onChange={(event) => setState(event.target.value)}><MenuItem value="">All statuses</MenuItem><MenuItem value="pending_approval">Pending approval</MenuItem><MenuItem value="approved">Approved</MenuItem><MenuItem value="rejected">Rejected</MenuItem><MenuItem value="executing">Executing</MenuItem><MenuItem value="succeeded">Succeeded</MenuItem><MenuItem value="failed">Failed</MenuItem><MenuItem value="denied">Denied</MenuItem></Select></FormControl>
          </Stack>
          {actions.isLoading && <CircularProgress aria-label="Loading governed actions" />}
          {actions.isError && <Alert severity="error">Governed actions could not be loaded.</Alert>}
          {actions.data?.length === 0 && <Alert severity="info">No actions match this queue.</Alert>}
          {actions.data?.map((action) => (
            <GovernanceReviewCard
              key={action.id}
              action={action}
              busy={review.isPending && review.variables?.action.id === action.id}
              error={review.isError && review.variables?.action.id === action.id ? "The review could not be saved. Refresh in case the recommendation changed." : null}
              onReview={(decision, reason) => review.mutate({ action, decision, reason })}
            />
          ))}
        </Stack>
      )}

      {tab === 1 && (
        <Stack spacing={2}>
          {evaluations.isLoading && <CircularProgress aria-label="Loading agent evaluations" />}
          {evaluations.isError && <Alert severity="error">Agent evaluation datasets could not be loaded.</Alert>}
          {evaluations.data?.length === 0 && <Alert severity="info">No evaluation datasets have been created.</Alert>}
          {evaluations.data?.map((dataset) => (
            <Paper key={dataset.id} variant="outlined" sx={{ p: 2 }}>
              <Stack spacing={1}>
                <Stack direction="row" gap={1} alignItems="center"><Typography variant="h6" sx={{ flex: 1 }}>{dataset.name} · v{dataset.version}</Typography><Chip label={`${dataset.pending_count} pending`} size="small" color={dataset.pending_count ? "warning" : "default"} /><Chip label={dataset.status} size="small" /><Chip label={dataset.regression.passed ? "Regression passed" : "Not passed"} size="small" color={dataset.regression.passed ? "success" : "warning"} /></Stack>
                <Typography color="text.secondary">{dataset.description ?? dataset.regression.criteria}</Typography>
                <Typography variant="body2">Production: {dataset.comparison.production.reviewed} reviewed · score {dataset.comparison.production.average_score ?? "—"} · {dataset.comparison.production.policy_violations} violations</Typography>
                <Typography variant="body2">Candidate: {dataset.comparison.candidate.reviewed} reviewed · score {dataset.comparison.candidate.average_score ?? "—"} · {dataset.comparison.candidate.policy_violations} violations</Typography>
              </Stack>
            </Paper>
          ))}
        </Stack>
      )}
    </Stack>
  );
}
