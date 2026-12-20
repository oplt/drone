import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ModelAssistedPrelabelControls } from "./ModelAssistedPrelabelControls";

const createVisionPrelabels = vi.fn();

vi.mock("../workflows/vision/visionApi", () => ({
  createVisionPrelabels: (...args: unknown[]) => createVisionPrelabels(...args),
  getVisionPrelabelJob: vi.fn(),
}));

vi.mock("../hooks/useVisionModels", () => ({
  useVisionModels: () => ({
    data: [
      {
        id: "model-version-1",
        project_id: "project-1",
        name: "Weed detector",
        version: 2,
        status: "production",
      },
    ],
    isLoading: false,
  }),
}));

describe("ModelAssistedPrelabelControls", () => {
  beforeEach(() => createVisionPrelabels.mockReset());

  it("keeps generated boxes in an explicit human-review state", async () => {
    createVisionPrelabels.mockResolvedValue({
      id: "job-1",
      image_id: "image-1",
      model_version_id: "model-version-1",
      status: "completed",
      proposal_count: 3,
      error: null,
    });
    const onComplete = vi.fn().mockResolvedValue(undefined);
    const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <ModelAssistedPrelabelControls
          imageId="image-1"
          projectId="project-1"
          disabled={false}
          onComplete={onComplete}
        />
      </QueryClientProvider>,
    );

    fireEvent.click(await screen.findByRole("button", { name: "Suggest boxes" }));

    await waitFor(() => expect(onComplete).toHaveBeenCalled());
    expect(createVisionPrelabels).toHaveBeenCalledWith("image-1", {
      model_version_id: "model-version-1",
    });
    expect(screen.getByRole("status")).toHaveTextContent(
      "Review, edit, or delete each box before confirming",
    );
  });
});
