import { describe, expect, it } from "vitest";
import { missionStatusPollInterval } from "../hooks/missionStatusPollInterval";

describe("missionStatusPollInterval", () => {
  it("slows idle polling but keeps active flights responsive", () => {
    expect(missionStatusPollInterval(null, 5_000, false)).toBe(30_000);
    expect(missionStatusPollInterval("flight-1", 5_000, false)).toBe(5_000);
  });

  it("uses a longer interval when the page is hidden", () => {
    expect(missionStatusPollInterval(null, 5_000, true)).toBe(120_000);
    expect(missionStatusPollInterval("flight-1", 5_000, true)).toBe(60_000);
  });
});
