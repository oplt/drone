import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as adminApi from "../api/adminApi";
import { AdminAuditTab } from "./AdminAuditTab";
import { AdminUsageTab } from "./AdminUsageTab";

function renderWithQueries(node: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>{node}</QueryClientProvider>,
  );
}

describe("Phase 9 admin governance", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("shows every organization usage dimension", async () => {
    vi.spyOn(adminApi, "fetchAdminComputeOverview").mockResolvedValue({
      usage: [{
        org_id: 7, organization_name: "North Farm",
        active_analyses: 0, active_training_jobs: 0,
        analyses_this_month: 3, media_processed_this_month: 8,
        gpu_minutes_today: 2, gpu_minutes_this_month: 14.5,
        training_minutes_this_month: 9.25, storage_bytes: 2048,
        exports_this_month: 4, api_requests_this_minute: 1,
        api_requests_this_month: 120, queued_requests: 0,
      }],
      page: 1, page_size: 200, total_organizations: 1,
    });
    renderWithQueries(<AdminUsageTab />);
    expect(await screen.findByRole("table", { name: /organization usage/i })).toBeVisible();
    expect(screen.getByText("North Farm · 7")).toBeVisible();
    expect(screen.getByText("14.5")).toBeVisible();
    expect(screen.getByText("120")).toBeVisible();
  });

  it("submits organization and outcome audit filters", async () => {
    const search = vi.spyOn(adminApi, "fetchOperationalAudit").mockResolvedValue({
      events: [], limit: 200,
    });
    renderWithQueries(<AdminAuditTab />);
    await waitFor(() => expect(search).toHaveBeenCalled());
    fireEvent.change(screen.getByLabelText("Organization ID"), { target: { value: "9" } });
    fireEvent.mouseDown(screen.getByLabelText("Outcome"));
    fireEvent.click(await screen.findByRole("option", { name: "Denied" }));
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    await waitFor(() => expect(search).toHaveBeenLastCalledWith(
      expect.objectContaining({ orgId: "9", outcome: "denied" }),
    ));
  });
});
