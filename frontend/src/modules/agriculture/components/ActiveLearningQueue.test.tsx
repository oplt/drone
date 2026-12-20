import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { visionKeys } from "../hooks/useVisionModels";
import type { ActiveLearningCandidate, VisionProject } from "../workflows/vision/visionTypes";
import { ActiveLearningQueue } from "./ActiveLearningQueue";

const project: VisionProject = {
  id: "project-1",
  name: "Tomato detector",
  description: null,
  crop: "tomato",
  capability_id: "object_detection",
  task_type: "detection",
  status: "draft",
  classes: [],
  dataset_count: 0,
  latest_dataset_status: null,
  latest_model_version: null,
  production_model_version: null,
  created_at: "2026-08-01T00:00:00Z",
  updated_at: "2026-08-01T00:00:00Z",
};

const candidate = (id: string): ActiveLearningCandidate => ({
  id,
  source_observation_id: `observation-${id}`,
  source_evidence_id: `evidence-${id}`,
  source_run_id: "run-1",
  model_version: "model-v1",
  observation_class: "weed",
  field_id: 7,
  score: 0.72,
  reasons: [
    {
      code: "low_confidence",
      contribution: 0.2,
      value: 0.3,
      explanation: "Low confidence",
    },
  ],
  evidence: { preview_url: `/preview-${id}.jpg` },
  review_state: "pending",
  duplicate_count: 1,
  dismissal_reason: null,
  accepted_dataset_id: null,
  accepted_image_id: null,
  created_at: "2026-08-01T00:00:00Z",
  updated_at: "2026-08-01T00:00:00Z",
});

describe("ActiveLearningQueue", () => {
  it("requires an explicit safeguard for bulk materialization", () => {
    const client = new QueryClient({
      defaultOptions: { queries: { staleTime: Infinity } },
    });
    client.setQueryData(
      visionKeys.activeLearning({ review_state: "pending" }),
      {
        items: [candidate("one"), candidate("two")],
        total: 2,
        offset: 0,
        limit: 50,
      },
    );
    client.setQueryData(visionKeys.datasets(project.id), []);
    render(
      <QueryClientProvider client={client}>
        <ActiveLearningQueue
          projects={[project]}
          currentProjectId={project.id}
        />
      </QueryClientProvider>,
    );
    screen
      .getAllByRole("checkbox", { name: "weed" })
      .forEach((box) => fireEvent.click(box));
    const add = screen.getByRole("button", { name: /add to dataset vnext/i });
    expect(add).toBeDisabled();
    fireEvent.click(
      screen.getByRole("checkbox", { name: /reviewed this bulk action/i }),
    );
    expect(add).toBeEnabled();
  });
});
