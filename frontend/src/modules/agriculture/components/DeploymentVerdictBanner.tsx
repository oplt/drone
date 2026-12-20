import { Alert } from "@mui/material";
import { summarizeDeploymentVerdict } from "../workflows/vision/deploymentVerdict";
import type { MetricSummary } from "../workflows/vision/visionTypes";

export function DeploymentVerdictBanner({
  summary,
  baselineSummary,
  gate,
}: {
  summary: MetricSummary;
  baselineSummary?: MetricSummary;
  gate?: { eligible?: boolean; failed_reasons?: string[] };
}) {
  const verdict = summarizeDeploymentVerdict(summary, baselineSummary, gate);
  const severity =
    verdict.tone === "success"
      ? "success"
      : verdict.tone === "error"
        ? "error"
        : verdict.tone === "warning"
          ? "warning"
          : "info";
  return (
    <Alert severity={severity}>
      <strong>{verdict.headline}</strong>
      {verdict.detail ? ` ${verdict.detail}` : null}
    </Alert>
  );
}
