import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AgricultureFieldEvolutionPanel } from "./AgricultureFieldEvolutionPanel";

vi.mock("../hooks", () => ({
  useAgricultureFieldEvolution: () => ({
    data: {
      field_id: 1,
      methodology_version: "field_evolution.v1",
      crop_context: { crop_type: "maize", growth_stage: "V6", complete: true },
      comparable_flight_count: 2,
      families: [
        {
          family: "weed_pressure",
          label: "Weed pressure",
          state: "expanding",
          narrative: "Weed pressure expanded 24% since previous comparable flight.",
          series: [
            { flight_id: "f1", created_at: null, area_m2: 10, count: 1, run_id: "r1", model_versions: {} },
            { flight_id: "f2", created_at: null, area_m2: 12.4, count: 1, run_id: "r2", model_versions: {} },
          ],
          net_area_delta_m2: 2.4,
          net_area_delta_pct: 24,
          last_pair_status: "completed",
          confidence: 0.7,
          observation_types: ["weed"],
          uncertainty: {},
          provenance: { source_runs: { current: "r2" }, comparison_id: "cmp-1" },
        },
      ],
      intervention_outcomes: [
        {
          zone_id: "z1",
          name: "North weeds",
          category: "weed_control",
          family: "weed_pressure",
          approved_at: null,
          source_flight_id: "f1",
          follow_up_flight_id: "f2",
          before_area_m2: 10,
          after_area_m2: 4,
          delta_area_m2: -6,
          outcome: "improved",
          confidence: 0.8,
          uncertainty: {},
          provenance: {},
        },
      ],
      gaps: [],
      provenance: {},
      uncertainty: {},
    },
    isLoading: false,
    isError: false,
  }),
}));

describe("AgricultureFieldEvolutionPanel", () => {
  it("shows family evolution, crop context, and intervention follow-up", () => {
    render(<AgricultureFieldEvolutionPanel fieldId={1} />);
    expect(screen.getByText(/Weed pressure expanded 24%/i)).toBeInTheDocument();
    expect(screen.getByText(/10.0 → 12.4 m²/i)).toBeInTheDocument();
    expect(screen.getByText("maize")).toBeInTheDocument();
    expect(screen.getByText(/North weeds/i)).toBeInTheDocument();
    expect(screen.getByText(/improved/i)).toBeInTheDocument();
    expect(screen.getByText(/Candidate change, not an agronomic diagnosis/i)).toBeInTheDocument();
  });
});
