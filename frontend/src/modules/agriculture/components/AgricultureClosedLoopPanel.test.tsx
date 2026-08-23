import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AgricultureClosedLoopPanel } from "./AgricultureClosedLoopPanel";

vi.mock("../workflows/phase11/hooks", () => ({
  useAgricultureClosedLoop: () => ({
    data: {
      field_id: 1,
      methodology_version: "closed_loop.v1",
      stages: [
        { id: "proposal", status: "ready" },
        { id: "approval", status: "ready" },
        { id: "execution", status: "waiting" },
      ],
      proposals: [
        {
          id: "act-1",
          action_kind: "agriculture.inspection_proposal",
          state: "approved",
          risk_level: "medium",
          physical_actuation: false,
          execution_allowed: true,
        },
      ],
      fail_safe: { physical_actuation: false },
      uncertainty: {},
    },
    isError: false,
  }),
  useExecuteAgricultureClosedLoop: () => ({ mutate: vi.fn(), isPending: false }),
}));

describe("AgricultureClosedLoopPanel", () => {
  it("keeps execution digital and shows the governed loop stages", () => {
    render(<AgricultureClosedLoopPanel fieldId={1} />);
    expect(screen.getByText(/Physical actuation is never executed here/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Record digital execution/i })).toBeEnabled();
    expect(screen.getByText(/proposal: ready/i)).toBeInTheDocument();
  });
});
