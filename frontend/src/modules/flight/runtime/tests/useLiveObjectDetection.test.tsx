import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { server } from "../../../../test/msw/server";
import { useLiveObjectDetection } from "../hooks/useLiveObjectDetection";

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

describe("useLiveObjectDetection", () => {
  afterEach(() => vi.unstubAllEnvs());

  it("does not call the absent API when support is off", async () => {
    vi.stubEnv("VITE_LIVE_DETECTION_API_ENABLED", "false");
    let requests = 0;
    server.use(
      http.get("*/api/ml/status", () => {
        requests += 1;
        return HttpResponse.json({
          running: false,
          frames_processed: 0,
          detections: [],
        });
      }),
    );

    const { result } = renderHook(() => useLiveObjectDetection(), { wrapper });
    expect(result.current.supported).toBe(false);
    expect(result.current.enabled).toBe(false);
    result.current.toggle();
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(requests).toBe(0);
  });

  it("fetches status only when the feature is enabled", async () => {
    vi.stubEnv("VITE_LIVE_DETECTION_API_ENABLED", "true");
    server.use(
      http.get("*/api/ml/status", () =>
        HttpResponse.json({
          running: true,
          frames_processed: 1,
          detections: [],
        }),
      ),
    );

    const { result } = renderHook(() => useLiveObjectDetection(), { wrapper });
    await waitFor(() => expect(result.current.enabled).toBe(true));
    expect(result.current.supported).toBe(true);
  });
});
