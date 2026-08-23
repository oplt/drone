import { describe, expect, it } from "vitest";
import { capabilitiesInPack } from "./types";

describe("solution pack capability filter", () => {
  it("hides capabilities that are not in the assigned pack", () => {
    const capabilities = [
      { id: "quality" },
      { id: "weed_detection" },
      { id: "stand_count" },
    ];
    const pack = {
      id: "weed_scouting",
      label: "Weed scouting",
      description: "",
      capability_ids: ["quality", "coverage", "weed_detection", "standing_water"],
      sensors: ["rgb"],
      capture_requirements: {},
      models: [],
      metrics: [],
      recommended_layers: [],
      action_templates: [],
      limitations: [],
      version: "solution_packs.v1",
    };
    expect(capabilitiesInPack(capabilities, pack).map((item) => item.id)).toEqual([
      "quality",
      "weed_detection",
    ]);
    expect(capabilitiesInPack(capabilities, null)).toHaveLength(3);
  });
});
