import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { GovernanceReviewCard } from "./GovernanceReviewCard";
import type { GovernedAction } from "../types";

const action: GovernedAction = {
  id: "action-1",
  org_id: 2,
  domain: "agriculture",
  subject_type: "analysis_run",
  subject_id: "run-1",
  action_kind: "agriculture.inspection_proposal",
  state: "pending_approval",
  recommendation: { summary: "Inspect the verified weed zone." },
  observation_refs: [{ finding_id: "finding-1" }],
  evidence_refs: [{ evidence_id: "evidence-1" }],
  model_version: "weed-cv-v4",
  uncertainty: { minimum_confidence: 0.84 },
  operational_rule: { rule_id: "rule-1" },
  risk_level: "medium",
  requires_approval: true,
  payload_checksum: "a".repeat(64),
  reviewed_by_user_id: null,
  review_reason: null,
  execution_result: {},
  created_at: "2026-08-22T10:00:00Z",
  updated_at: "2026-08-22T10:00:00Z",
  events: [{ id: "event-1", event_type: "recommendation.created", from_state: null, to_state: "pending_approval", reason: null, actor_user_id: 7, created_at: "2026-08-22T10:00:00Z" }],
};

describe("GovernanceReviewCard", () => {
  it("shows evidence, policy, decision controls, execution, and audit history", () => {
    const onReview = vi.fn();
    render(<GovernanceReviewCard action={action} onReview={onReview} />);
    expect(screen.getByText("Inspect the verified weed zone.")).toBeInTheDocument();
    expect(screen.getByText("1 evidence refs")).toBeInTheDocument();
    expect(screen.getByText("Execution")).toBeInTheDocument();
    expect(screen.getByText("Audit history")).toBeInTheDocument();
    fireEvent.change(screen.getByRole("textbox", { name: /Review reason/i }), {
      target: { value: "Evidence checked" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    expect(onReview).toHaveBeenCalledWith("approve", "Evidence checked");
  });
});
