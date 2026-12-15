import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { ReleasesPage } from "../pages/ReleasesPage";
import { SecurityDashboardPage } from "../pages/SecurityDashboardPage";
import { ObservabilityPage } from "../pages/ObservabilityPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ activeOrg: { id: "org-1", name: "Acme" } }),
}));

vi.mock("../api/client", () => ({
  apiRequest: vi.fn(async (path: string) => {
    if (path.includes("/security/dashboard")) {
      return {
        total_scans: 1, passed_scans: 1, failed_scans: 0,
        open_critical: 0, open_high: 0, open_medium: 0, open_low: 0,
        signed_images: 1, active_policies: 1, active_exceptions: 0, recent_notifications: 0,
      };
    }
    if (path.includes("/observability/metrics")) {
      return {
        pipeline_executions_total: 1, pipeline_success_rate: 100,
        builds_total: 1, builds_verified_total: 1,
        deployments_total: 1, deployment_success_rate: 100,
        rollbacks_total: 0, alerts_firing_total: 0,
      };
    }
    return [];
  }),
}));

describe("Phase 11 MVP E2E User Journeys", () => {
  it("renders release, security, and observability journeys", async () => {
    render(
      <MemoryRouter>
        <ReleasesPage />
        <SecurityDashboardPage />
        <ObservabilityPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Releases")).toBeInTheDocument();
    expect(await screen.findByText("DevSecOps Security Overview")).toBeInTheDocument();
    expect(await screen.findByText("Observability Overview")).toBeInTheDocument();
  });
});
