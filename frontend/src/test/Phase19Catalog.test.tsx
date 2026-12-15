import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { ServiceCatalogPage } from "../pages/ServiceCatalogPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({
    activeOrg: { id: "org-1", name: "Acme", slug: "acme", role: "owner" },
  }),
}));

const mockApiRequest = vi.fn();
vi.mock("../api/client", () => ({
  apiRequest: (...args: unknown[]) => mockApiRequest(...args),
}));

describe("Phase 19 Service Catalog UI", () => {
  beforeEach(() => {
    mockApiRequest.mockReset();
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path.startsWith("/catalog/services")) {
        return [
          {
            id: "svc-1",
            name: "payments-api",
            description: "Core payments",
            team_owner: "payments-team",
            technical_owner: "alice",
            lifecycle_status: "production",
            language: "python",
            framework: "fastapi",
            criticality: "tier1",
          },
        ];
      }
      if (path.startsWith("/catalog/dependencies")) return [];
      if (path.startsWith("/catalog/templates")) {
        return [
          {
            template_id: "fastapi-service",
            name: "FastAPI Microservice",
            version: "1.2.0",
            language: "python",
            framework: "fastapi",
            description: "Template",
          },
        ];
      }
      return [];
    });
  });

  it("renders service catalog entries and golden-path templates from API", async () => {
    render(
      <MemoryRouter>
        <ServiceCatalogPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("payments-api")).toBeInTheDocument();
    });
    expect(screen.getByText(/FastAPI Microservice v1\.2\.0/)).toBeInTheDocument();
  });
});
