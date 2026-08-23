import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AgricultureOutcomeLearningPanel } from "./AgricultureOutcomeLearningPanel";

vi.mock("../workflows/phase11/hooks", () => ({
  useAgricultureOutcomeLearning: () => ({
    data: {
      field_id: 1,
      methodology_version: "outcome_learning.v1",
      summary: { helped: 1, not_helped: 0, inconclusive: 0, model_error: 0 },
      rows: [
        {
          zone_id: "z1",
          name: "North weeds",
          family: "weed_pressure",
          zone_outcome: "improved",
          signal: "helped",
          observation_ids: ["obs-1"],
          field_outcome_status: "treated",
          action_id: "a1",
          action_state: "approved",
          action_kind: "agriculture.intervention_proposal",
          follow_up_flight_id: "f2",
          enqueue_active_learning: false,
          uncertainty: {},
        },
      ],
      feedback: { auto_retrain: false, active_learning_candidates: [] },
      uncertainty: {},
    },
    isError: false,
  }),
  useRefreshAgricultureOutcomeLearning: () => ({
    mutate: vi.fn(),
    isPending: false,
    data: undefined,
  }),
}));

describe("AgricultureOutcomeLearningPanel", () => {
  it("shows whether an authorized intervention was followed by improvement", () => {
    render(<AgricultureOutcomeLearningPanel fieldId={1} />);
    expect(screen.getByText(/North weeds/i)).toBeInTheDocument();
    expect(screen.getByText("helped: 1")).toBeInTheDocument();
    expect(screen.getByText(/Never auto-retrains/i)).toBeInTheDocument();
  });
});
