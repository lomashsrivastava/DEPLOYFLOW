import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { InfrastructurePage } from "../pages/InfrastructurePage";
import { TerraformModuleCatalogPage } from "../pages/TerraformModuleCatalogPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ activeOrg: { id: "org-1", name: "Acme" } }),
}));

vi.mock("../api/client", () => ({
  apiRequest: vi.fn(async () => []),
}));

describe("Phase 7 Terraform Pages", () => {
  it("renders infrastructure page", async () => {
    render(
      <MemoryRouter>
        <InfrastructurePage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Infrastructure (Terraform)")).toBeInTheDocument();
  });

  it("renders module catalog page", async () => {
    render(
      <MemoryRouter>
        <TerraformModuleCatalogPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Approved Terraform Module Catalog")).toBeInTheDocument();
  });

  it("renders repaired state, drift, workspace, and plan detail pages", async () => {
    const { TerraformStatePage } = await import("../pages/TerraformStatePage");
    const { InfrastructureDriftPage } = await import("../pages/InfrastructureDriftPage");
    const { TerraformWorkspacePage } = await import("../pages/TerraformWorkspacePage");
    const { TerraformPlanDetailsPage } = await import("../pages/TerraformPlanDetailsPage");

    render(
      <MemoryRouter>
        <TerraformStatePage />
        <InfrastructureDriftPage />
        <TerraformWorkspacePage />
        <TerraformPlanDetailsPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Terraform Encrypted State")).toBeInTheDocument();
    expect(await screen.findByText("Infrastructure Drift Detection")).toBeInTheDocument();
    expect(await screen.findByText("Run Drift Check")).toBeInTheDocument();
    expect(await screen.findByText("Terraform Plan Details")).toBeInTheDocument();
  });
});
