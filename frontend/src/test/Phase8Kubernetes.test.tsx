import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { KubernetesClustersPage } from "../pages/KubernetesClustersPage";
import { HelmReleasesPage } from "../pages/HelmReleasesPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ activeOrg: { id: "org-1", name: "Acme" } }),
}));

vi.mock("../api/client", () => ({
  apiRequest: vi.fn(async () => []),
}));

describe("Phase 8 Kubernetes & Helm Pages", () => {
  it("renders kubernetes clusters page", async () => {
    render(
      <MemoryRouter>
        <KubernetesClustersPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Kubernetes Clusters")).toBeInTheDocument();
  });

  it("renders helm releases page", async () => {
    render(
      <MemoryRouter>
        <HelmReleasesPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Helm Releases")).toBeInTheDocument();
  });

  it("renders repaired cluster details, workloads, and manifest validator pages", async () => {
    const { ClusterDetailsPage } = await import("../pages/ClusterDetailsPage");
    const { KubernetesWorkloadsPage } = await import("../pages/KubernetesWorkloadsPage");
    const { KubernetesConfigurationPage } = await import("../pages/KubernetesConfigurationPage");

    render(
      <MemoryRouter>
        <ClusterDetailsPage />
        <KubernetesWorkloadsPage />
        <KubernetesConfigurationPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Cluster Details")).toBeInTheDocument();
    expect(await screen.findByText("Kubernetes Workloads")).toBeInTheDocument();
    expect(await screen.findByText("Validate Manifest")).toBeInTheDocument();
  });
});
