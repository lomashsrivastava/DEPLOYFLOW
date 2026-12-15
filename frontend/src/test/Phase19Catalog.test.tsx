import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { ServiceCatalogPage } from "../pages/ServiceCatalogPage";

let currentAuthState = {
  activeOrg: { id: "org-1", name: "Acme", slug: "acme", role: "owner" },
};

vi.mock("../context/AuthContext", () => ({
  useAuth: () => currentAuthState,
}));

const mockApiRequest = vi.fn();
vi.mock("../api/client", () => ({
  apiRequest: (...args: unknown[]) => mockApiRequest(...args),
}));

describe("Phase 19 Service Catalog UI", () => {
  beforeEach(() => {
    currentAuthState = {
      activeOrg: { id: "org-1", name: "Acme", slug: "acme", role: "owner" },
    };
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

  it("renders service catalog entries, golden-path templates, and clears loading state", async () => {
    render(
      <MemoryRouter>
        <ServiceCatalogPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("payments-api")).toBeInTheDocument();
      expect(screen.queryByText("Loading service catalog...")).not.toBeInTheDocument();
    });
    expect(screen.getByText(/FastAPI Microservice v1\.2\.0/)).toBeInTheDocument();
  });

  it("displays an error message when API request fails", async () => {
    mockApiRequest.mockRejectedValueOnce(new Error("Catalog backend unavailable"));
    render(
      <MemoryRouter>
        <ServiceCatalogPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("Catalog backend unavailable")).toBeInTheDocument();
      expect(screen.queryByText("Loading service catalog...")).not.toBeInTheDocument();
    });
  });

  it("displays empty state when no services exist", async () => {
    mockApiRequest.mockImplementation(async () => []);
    render(
      <MemoryRouter>
        <ServiceCatalogPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("No services registered yet.")).toBeInTheDocument();
    });
  });

  it("reloads when active organization changes and ignores unstable object identity re-renders", async () => {
    const { rerender } = render(
      <MemoryRouter>
        <ServiceCatalogPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("payments-api")).toBeInTheDocument();
    });
    expect(mockApiRequest).toHaveBeenCalledTimes(3);

    // Re-render with a new object reference for the same org ID -> should NOT re-fetch
    currentAuthState = {
      activeOrg: { id: "org-1", name: "Acme", slug: "acme", role: "owner" },
    };
    rerender(
      <MemoryRouter>
        <ServiceCatalogPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledTimes(3);
    });

    // Change org ID -> should reload with new org_id
    currentAuthState = {
      activeOrg: { id: "org-2", name: "Beta", slug: "beta", role: "owner" },
    };
    rerender(
      <MemoryRouter>
        <ServiceCatalogPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith("/catalog/services?org_id=org-2");
    });
  });

  it("applies search and lifecycle filters to API queries", async () => {
    render(
      <MemoryRouter>
        <ServiceCatalogPage />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("payments-api")).toBeInTheDocument();
    });

    fireEvent.change(screen.getByPlaceholderText("Search services..."), {
      target: { value: "billing" },
    });
    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        "/catalog/services?org_id=org-1&search=billing"
      );
    });

    fireEvent.change(screen.getByDisplayValue("All lifecycles"), {
      target: { value: "production" },
    });
    await waitFor(() => {
      expect(mockApiRequest).toHaveBeenCalledWith(
        "/catalog/services?org_id=org-1&search=billing&lifecycle_status=production"
      );
    });
  });
});
