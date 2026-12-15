import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { SecurityDashboardPage } from "../pages/SecurityDashboardPage";
import { VulnerabilityManagementPage } from "../pages/VulnerabilityManagementPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ activeOrg: { id: "org-1", name: "Acme" } }),
}));

vi.mock("../api/client", () => ({
  apiRequest: vi.fn(async (path: string) => {
    if (path.includes("/security/dashboard")) {
      return {
        total_scans: 5,
        passed_scans: 4,
        failed_scans: 1,
        open_critical: 0,
        open_high: 2,
        open_medium: 1,
        open_low: 0,
        signed_images: 3,
        active_policies: 1,
        active_exceptions: 1,
        recent_notifications: 2,
      };
    }
    return [];
  }),
}));

describe("Phase 10 DevSecOps Security Pages", () => {
  it("renders security dashboard summary", async () => {
    render(
      <MemoryRouter>
        <SecurityDashboardPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("DevSecOps Security Overview")).toBeInTheDocument();
    expect(await screen.findByText("4 passed / 1 failed")).toBeInTheDocument();
  });

  it("renders vulnerability management page", async () => {
    render(
      <MemoryRouter>
        <VulnerabilityManagementPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Vulnerability Management")).toBeInTheDocument();
  });
});
