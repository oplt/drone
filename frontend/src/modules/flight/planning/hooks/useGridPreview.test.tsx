import { renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { afterEach, describe, expect, it, vi } from "vitest";
import { server } from "../../../../test/msw/server";
import { clearAppLogsForTests, getAppLogs } from "../../../../shared/logging";
import { useGridPreview } from "./useGridPreview";

vi.mock("../../../platform/session", () => ({ getSessionMarker: () => "1" }));

afterEach(() => clearAppLogsForTests());

describe("useGridPreview", () => {
  it("keeps validation detail and logs safe plan parameters with request id", async () => {
    server.use(
      http.post("*/tasks/missions/grid-preview", () =>
        HttpResponse.json(
          { detail: "Polygon is too small" },
          { status: 400, headers: { "X-Request-ID": "preview-123" } },
        ),
      ),
    );
    const { result } = renderHook(() =>
      useGridPreview({
        fieldBorder: [
          [4, 50],
          [4.01, 50],
          [4.01, 50.01],
        ],
        gridParams: {
          row_spacing_m: 7.5,
          grid_angle_deg: 0,
          safety_inset_m: 1.5,
          pattern_mode: "boustrophedon",
          crosshatch_angle_offset_deg: 90,
          start_corner: "auto",
          lane_strategy: "serpentine",
          row_stride: 1,
          row_phase_m: 0,
        },
        debounceMs: 0,
      }),
    );

    await waitFor(() =>
      expect(result.current.error).toBe("Polygon is too small"),
    );
    const entry = getAppLogs().find(
      (event) => event.message === "Grid preview rejected",
    );
    expect(entry).toMatchObject({
      requestId: "preview-123",
      details: {
        reason: "Polygon is too small",
        vertex_count: 3,
        row_spacing_m: 7.5,
      },
    });
    expect(JSON.stringify(entry)).not.toContain("4.01");
  });
});
