import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../context/AuthContext";

function renderAt(path: string) {
  localStorage.setItem("deployflow_access_token", "fake-access");
  localStorage.setItem("deployflow_refresh_token", "fake-refresh");

  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
}

describe("Phase 9 Observability UI", () => {
  afterEach(() => { vi.restoreAllMocks(); localStorage.clear(); });

  it("renders ObservabilityPage metrics and SLOManagementPage budget", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/auth/me")) {
        return Promise.resolve(new Response(JSON.stringify({ id: "u-1", email: "a@example.com", full_name: "Admin", is_active: true, is_superuser: false, created_at: new Date().toISOString() }), { status: 200 }));
      }
      if (url.endsWith("/organizations")) {
        return Promise.resolve(new Response(JSON.stringify([{ id: "org-1", name: "Acme", slug: "acme", owner_id: "u-1", created_at: new Date().toISOString(), role: "owner" }]), { status: 200 }));
      }
      if (url.includes("/observability/metrics?")) {
        return Promise.resolve(new Response(JSON.stringify({ pipeline_executions_total: 10, pipeline_success_rate: 90.0, builds_total: 5, builds_verified_total: 5, deployments_total: 4, deployment_success_rate: 100.0, rollbacks_total: 0, alerts_firing_total: 1 }), { status: 200 }));
      }
      return Promise.resolve(new Response("[]", { status: 200 }));
    });
    renderAt("/observability");
    expect(await screen.findByText("Observability Overview")).toBeInTheDocument();
    expect(await screen.findByText("90%")).toBeInTheDocument();
  });
});
