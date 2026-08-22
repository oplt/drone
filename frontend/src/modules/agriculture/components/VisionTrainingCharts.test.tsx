import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { visionKeys } from "../hooks/useVisionModels";
import { VisionTrainingCharts } from "./VisionTrainingCharts";

vi.mock("@mui/x-charts/LineChart", () => ({
  LineChart: ({ series }: { series: Array<{ label: string }> }) => (
    <div data-testid="metric-chart">
      {series.map((item) => item.label).join(", ")}
    </div>
  ),
}));

describe("VisionTrainingCharts", () => {
  it("renders persisted series and handles missing GPU metrics", () => {
    const client = new QueryClient({
      defaultOptions: { queries: { staleTime: Infinity } },
    });
    client.setQueryData(visionKeys.trainingMetrics("run-1"), {
      run_id: "run-1",
      series: [
        {
          attempt: 1,
          epoch: 1,
          train_loss: 1.2,
          val_loss: 1.4,
          precision: 0.7,
          recall: 0.6,
          map50: 0.65,
          map50_95: 0.4,
          epoch_duration_seconds: 12,
          learning_rate: 0.001,
          gpu_utilization: null,
          gpu_memory_mb: null,
          recorded_at: "2026-08-01T00:00:00Z",
        },
      ],
    });
    render(
      <QueryClientProvider client={client}>
        <VisionTrainingCharts runId="run-1" />
      </QueryClientProvider>,
    );
    expect(screen.getAllByTestId("metric-chart")).toHaveLength(4);
    expect(screen.getByText("Training loss, Validation loss")).toBeVisible();
    expect(
      screen.getByText(/trainer did not report this series/i),
    ).toBeVisible();
  });
});
