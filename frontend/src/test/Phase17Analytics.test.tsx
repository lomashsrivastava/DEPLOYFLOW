import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AnalyticsPage } from "../pages/AnalyticsPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ activeOrg: { id: "org-1", name: "Acme" } }),
}));

vi.mock("../api/client", () => ({
  apiRequest: vi.fn(async (path: string) => {
    if (path.includes("/analytics/dora")) {
      return {
        window_days: 30, data_available: false,
        deployment_frequency_per_day: null, lead_time_minutes_avg: null,
        change_failure_rate_pct: null, mttr_minutes_avg: null,
        sample_sizes: { deployments: 0, pipeline_executions: 0, rollbacks: 0 },
      };
    }
    return { data_available: false, total_cost_usd: null, cost_types_present: [], idle_recommendations: [], budget_alerts: [] };
  }),
}));

describe("Phase 17 DORA & FinOps UI", () => {
  it("renders analytics page with unavailable indicators", async () => {
    render(
      <MemoryRouter>
        <AnalyticsPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("DORA Metrics & FinOps Analytics")).toBeInTheDocument();
  });
});
