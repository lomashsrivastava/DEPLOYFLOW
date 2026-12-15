import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../context/AuthContext";

function renderPipelines() {
  localStorage.setItem("deployflow_access_token", "fake-access");
  localStorage.setItem("deployflow_refresh_token", "fake-refresh");

  return render(
    <MemoryRouter initialEntries={["/pipelines"]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
}

function mockPipelineApis() {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
    const url = typeof input === "string" ? input : input.toString();
    if (url.endsWith("/auth/me")) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            id: "u-1",
            email: "admin@example.com",
            full_name: "Admin",
            is_active: true,
            is_superuser: false,
            created_at: new Date().toISOString(),
          }),
          { status: 200 }
        )
      );
    }
    if (url.endsWith("/organizations")) {
      return Promise.resolve(
        new Response(
          JSON.stringify([
            {
              id: "org-1",
              name: "Acme Org",
              slug: "acme-org",
              owner_id: "u-1",
              created_at: new Date().toISOString(),
              role: "owner",
            },
          ]),
          { status: 200 }
        )
      );
    }
    if (url.includes("/dashboard/pipeline-summary")) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            total_pipelines: 1,
            published_workflows: 1,
            total_runs: 1,
            active_runs: 0,
            successful_runs: 1,
            failed_runs: 0,
          }),
          { status: 200 }
        )
      );
    }
    if (url.includes("/repositories?")) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            items: [{ id: "repo-1", full_name: "acme/api", default_branch: "main" }],
            total: 1,
            page: 1,
            per_page: 100,
          }),
          { status: 200 }
        )
      );
    }
    if (url.includes("/pipelines/validate")) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            valid: true,
            errors: [],
            generated_workflow_yaml: "name: DEPLOYFLOW: Demo\non:\n  workflow_dispatch: {}",
          }),
          { status: 200 }
        )
      );
    }
    if (url.includes("/pipelines?") && (!init || init.method === undefined || init.method === "GET")) {
      return Promise.resolve(
        new Response(
          JSON.stringify([
            {
              id: "pl-1",
              organization_id: "org-1",
              repository_id: "repo-1",
              name: "Backend CI",
              pipeline_type: "ci",
              branch: "main",
              config_yaml: "version: '1'",
              config_json: null,
              workflow_path: ".github/workflows/deployflow-pl-1.yml",
              workflow_status: "published",
              workflow_commit_sha: "abc123",
              workflow_version: 1,
              github_workflow_id: 101,
              is_active: true,
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
            },
          ]),
          { status: 200 }
        )
      );
    }
    if (url.includes("/pipelines/pl-1/runs") && init?.method === "POST") {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            id: "run-1",
            pipeline_id: "pl-1",
            trigger_type: "workflow_dispatch",
            commit_sha: "abc123",
            branch: "main",
            github_run_id: 888,
            github_run_attempt: 1,
            workflow_url: null,
            status: "pending",
            started_at: new Date().toISOString(),
            finished_at: null,
            duration_seconds: null,
            error_summary: null,
            created_at: new Date().toISOString(),
          }),
          { status: 201 }
        )
      );
    }
    if (url.includes("/pipelines/pl-1/runs")) {
      return Promise.resolve(new Response(JSON.stringify([]), { status: 200 }));
    }
    if (url.includes("/pipelines/pl-1/yaml-preview")) {
      return Promise.resolve(new Response("name: DEPLOYFLOW: Backend CI", { status: 200 }));
    }
    return Promise.resolve(new Response("{}", { status: 404 }));
  });
}

describe("DEPLOYFLOW Frontend Phase 3 — Pipelines & Builder", () => {
  it("renders pipeline summary, list, and dispatches a manual run", async () => {
    mockPipelineApis();
    renderPipelines();

    await waitFor(() => {
      expect(screen.getByText("Backend CI")).toBeInTheDocument();
      expect(screen.getByText("Total Pipelines")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /^Run$/i }));
    await waitFor(() => {
      expect(screen.getByText(/Run dispatch requested/i)).toBeInTheDocument();
    });
  });

  it("opens visual pipeline builder, validates, and previews generated YAML", async () => {
    mockPipelineApis();
    renderPipelines();

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /New Pipeline/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /New Pipeline/i }));
    expect(screen.getByText(/Visual Pipeline Builder/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Validate & Preview YAML/i }));
    await waitFor(() => {
      expect(screen.getByText(/Configuration is valid/i)).toBeInTheDocument();
      expect(screen.getByText(/Generated GitHub Actions YAML/i)).toBeInTheDocument();
    });
  });
});
