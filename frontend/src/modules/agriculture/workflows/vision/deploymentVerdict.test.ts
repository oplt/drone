import { describe, expect, it } from "vitest";
import { summarizeDeploymentVerdict } from "./deploymentVerdict";
import type { MetricSummary } from "./visionTypes";

const current: MetricSummary = {
  precision: 0.92,
  recall: 0.88,
  f1: 0.9,
  map50: 0.91,
  map75: 0.78,
  map50_95: 0.68,
};

const baseline: MetricSummary = {
  precision: 0.9,
  recall: 0.86,
  f1: 0.88,
  map50: 0.89,
  map75: 0.76,
  map50_95: 0.66,
};

describe("summarizeDeploymentVerdict", () => {
  it("recommends deployment when release gate passes", () => {
    const verdict = summarizeDeploymentVerdict(current, baseline, {
      eligible: true,
    });
    expect(verdict.headline).toMatch(/Recommended for deployment/i);
    expect(verdict.tone).toBe("success");
  });

  it("flags regression against production", () => {
    const verdict = summarizeDeploymentVerdict(
      { ...current, map50: 0.82 },
      baseline,
      { eligible: false },
    );
    expect(verdict.headline).toMatch(/Not recommended vs production/i);
    expect(verdict.tone).toBe("error");
  });

  it("surfaces release gate blockers", () => {
    const verdict = summarizeDeploymentVerdict(current, baseline, {
      eligible: false,
      failed_reasons: ["reviewer approval is required"],
    });
    expect(verdict.headline).toMatch(/Blocked pending release checks/i);
    expect(verdict.detail).toMatch(/reviewer approval/i);
  });
});
