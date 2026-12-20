import {
  CORE_COMPARISON_METRICS,
  compareMetricValues,
  type MetricComparisonSpec,
} from "./evaluationMetricDeltas";
import type { MetricSummary } from "./visionTypes";

export type DeploymentVerdictTone = "success" | "warning" | "error" | "info";

export type DeploymentVerdict = {
  tone: DeploymentVerdictTone;
  headline: string;
  detail?: string;
};

type ReleaseGateLike = {
  eligible?: boolean;
  failed_reasons?: string[];
};

function firstRegression(
  current: MetricSummary,
  baseline: MetricSummary | undefined,
): {
  spec: MetricComparisonSpec;
  direction: ReturnType<typeof compareMetricValues>;
} | null {
  if (!baseline) return null;
  for (const spec of CORE_COMPARISON_METRICS) {
    const direction = compareMetricValues(
      current[spec.key],
      baseline[spec.key],
      {
        higherIsBetter: spec.higherIsBetter,
      },
    );
    if (direction === "worse") {
      return { spec, direction };
    }
  }
  return null;
}

export function summarizeDeploymentVerdict(
  current: MetricSummary,
  baseline: MetricSummary | undefined,
  gate: ReleaseGateLike | undefined,
): DeploymentVerdict {
  if (gate?.eligible) {
    return {
      tone: "success",
      headline: "Recommended for deployment",
      detail: baseline
        ? "Core metrics meet release gates and compare favorably to production."
        : "Release gates passed.",
    };
  }
  const regression = firstRegression(current, baseline);
  if (regression) {
    return {
      tone: "error",
      headline: "Not recommended vs production",
      detail: `${regression.spec.label} regressed against the current production model.`,
    };
  }
  if (gate?.failed_reasons?.length) {
    return {
      tone: "warning",
      headline: "Blocked pending release checks",
      detail: gate.failed_reasons.join("; "),
    };
  }
  if (baseline) {
    return {
      tone: "info",
      headline: "Metrics improved vs production",
      detail: "Complete reviewer sign-off and release checks before deploying.",
    };
  }
  return {
    tone: "info",
    headline: "Evaluation ready for review",
    detail:
      "Compare against production and complete release checks before deploying.",
  };
}
