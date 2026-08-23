import { describe, expect, it } from "vitest";
import {
  agricultureEventInvalidationKeys,
  agricultureMutationInvalidationKeys,
} from "./invalidation";
import { agricultureInvalidationKeys, agricultureKeys } from "./queryKeys";

describe("agriculture mutation invalidation map", () => {
  it("scopes media uploads to the flight inventory key", () => {
    expect(
      agricultureMutationInvalidationKeys("uploadMedia", { flightId: "f-1" }),
    ).toEqual([agricultureKeys.mediaInventory("f-1")]);
  });

  it("invalidates the alerts prefix after ack or assign", () => {
    expect(agricultureMutationInvalidationKeys("ackAlert")).toEqual([
      agricultureInvalidationKeys.alerts(),
    ]);
    expect(agricultureInvalidationKeys.alerts()).toEqual(["agriculture", "alerts"]);
  });

  it("refreshes observations, findings, and evidence after review", () => {
    expect(
      agricultureMutationInvalidationKeys("reviewObservation", {
        runId: "run-1",
        observationId: "obs-1",
      }),
    ).toEqual([
      agricultureKeys.observations("run-1"),
      agricultureKeys.findings("run-1"),
      agricultureKeys.evidence("obs-1"),
    ]);
  });
});

describe("agriculture event invalidation keys", () => {
  it("does not use the global agriculture prefix", () => {
    const keys = agricultureEventInvalidationKeys("stage.progress", {
      runId: "run-1",
    });
    expect(keys).not.toContainEqual(agricultureKeys.all);
    expect(keys).toEqual([
      agricultureKeys.analysisRun("run-1"),
      agricultureKeys.qualityRun("run-1"),
      agricultureKeys.stage("run-1"),
    ]);
  });

  it("refreshes findings when a stage completes", () => {
    expect(
      agricultureEventInvalidationKeys("stage.completed", { runId: "run-1" }),
    ).toEqual(
      expect.arrayContaining([
        agricultureKeys.findings("run-1"),
        agricultureKeys.observations("run-1"),
        agricultureKeys.fusion("run-1"),
      ]),
    );
  });

  it("refreshes review surfaces when a run completes", () => {
    const keys = agricultureEventInvalidationKeys("run.completed", {
      runId: "run-9",
    });
    expect(keys).toEqual(
      expect.arrayContaining([
        agricultureKeys.analysisRun("run-9"),
        agricultureKeys.observations("run-9"),
        agricultureKeys.findings("run-9"),
        agricultureKeys.report("run-9"),
      ]),
    );
  });

  it("scopes export events to export queries", () => {
    expect(
      agricultureEventInvalidationKeys("export.completed", { runId: "run-2" }),
    ).toEqual([agricultureKeys.exports("run-2")]);
  });
});
