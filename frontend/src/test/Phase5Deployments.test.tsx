import { fireEvent, render, screen, waitFor } from "@testing-library/react";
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

function mockPhase5Apis() {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
    const url = typeof input === "string" ? input : input.toString();
    const method = init?.method ?? "GET";

    if (url.endsWith("/auth/me")) {
      return Promise.resolve(new Response(JSON.stringify({ id: "u-1", email: "admin@example.com", full_name: "Admin User", is_active: true, is_superuser: false, created_at: new Date().toISOString() }), { status: 200 }));
    }
    if (url.endsWith("/organizations")) {
      return Promise.resolve(new Response(JSON.stringify([{ id: "org-1", name: "Acme Org", slug: "acme-org", owner_id: "u-1", created_at: new Date().toISOString(), role: "owner" }]), { status: 200 }));
    }
    if (url.includes("/environments") && method === "GET") {
      return Promise.resolve(new Response(JSON.stringify([{ id: "env-prod", organization_id: "org-1", name: "production", env_type: "production", url: "https://prod.example.com", health_check_url: null, requires_approval: true, allow_self_approval: false, is_archived: false, max_concurrent_deployments: 1, variables_json: {}, created_at: new Date().toISOString(), updated_at: new Date().toISOString() }]), { status: 200 }));
    }
    if (url.includes("/targets") && url.includes("/validate") && method === "POST") {
      return Promise.resolve(new Response(JSON.stringify({ id: "tgt-1", organization_id: "org-1", environment_id: "env-prod", name: "prod-cluster-1", target_type: "mock_sandbox", is_enabled: true, connection_status: "connected", config_json: {}, last_health_check_at: new Date().toISOString(), last_deployed_at: null, created_at: new Date().toISOString(), updated_at: new Date().toISOString() }), { status: 200 }));
    }
    if (url.includes("/targets") && method === "GET") {
      return Promise.resolve(new Response(JSON.stringify([{ id: "tgt-1", organization_id: "org-1", environment_id: "env-prod", name: "prod-cluster-1", target_type: "mock_sandbox", is_enabled: true, connection_status: "unverified", config_json: {}, last_health_check_at: null, last_deployed_at: null, created_at: new Date().toISOString(), updated_at: new Date().toISOString() }]), { status: 200 }));
    }
    if (url.includes("/approvals/pending")) {
      return Promise.resolve(new Response(JSON.stringify([{ id: "dep-pending", organization_id: "org-1", environment_id: "env-prod", image_id: "img-1", pipeline_id: null, target_type: "mock_sandbox", status: "pending_approval", image_digest: "sha256:" + "a".repeat(64), canonical_image_ref: "ghcr.io/acme/api@sha256:" + "a".repeat(64), approval_status: "pending_approval", approval_expires_at: new Date(Date.now() + 3600000).toISOString(), rollout_strategy: "single", idempotency_key: null, approved_by: null, deployed_by: "u-1", started_at: null, finished_at: null, failure_reason: null, created_at: new Date().toISOString(), updated_at: new Date().toISOString(), target_executions: [] }]), { status: 200 }));
    }
    if (url.includes("/images?")) {
      return Promise.resolve(new Response(JSON.stringify([{ id: "img-1", organization_id: "org-1", repository_id: "repo-1", image_name: "acme/api", tag: "sha-" + "b".repeat(40), commit_sha: "b".repeat(40), digest: "sha256:" + "a".repeat(64), registry: "ghcr.io", build_status: "verified", dockerfile_path: "Dockerfile", context_path: ".", target_stage: null, platform: "linux/amd64", additional_tags_json: [], canonical_ref: "ghcr.io/acme/api@sha256:" + "a".repeat(64), digest_verified: true, size_bytes: 1024, vulnerability_status: "pending", error_summary: null, sbom_format: "spdx-json", sbom_tool: "syft", sbom_tool_version: "1.0.0", sbom_generated_at: new Date().toISOString(), created_at: new Date().toISOString() }]), { status: 200 }));
    }
    if (url.includes("/deployments/dep-1/logs")) {
      return Promise.resolve(new Response(JSON.stringify({ deployment_id: "dep-1", status: "partially_succeeded", logs: "[node-1] deployed [REDACTED]", target_logs: [] }), { status: 200 }));
    }
    if (url.includes("/deployments?")) {
      return Promise.resolve(new Response(JSON.stringify([{ id: "dep-1", organization_id: "org-1", environment_id: "env-prod", image_id: "img-1", pipeline_id: null, target_type: "multi_target", status: "partially_succeeded", image_digest: "sha256:" + "a".repeat(64), canonical_image_ref: "ghcr.io/acme/api@sha256:" + "a".repeat(64), approval_status: "approved", approval_expires_at: null, rollout_strategy: "sequential", idempotency_key: null, approved_by: "u-2", deployed_by: "u-1", started_at: new Date().toISOString(), finished_at: new Date().toISOString(), failure_reason: "1 of 2 failed", created_at: new Date().toISOString(), updated_at: new Date().toISOString(), target_executions: [{ id: "te-1", deployment_id: "dep-1", target_id: "tgt-1", target_name: "node-1", target_type: "mock_sandbox", status: "succeeded", execution_order: 1, logs: "ok", error_summary: null, started_at: new Date().toISOString(), finished_at: new Date().toISOString() }, { id: "te-2", deployment_id: "dep-1", target_id: "tgt-2", target_name: "node-2", target_type: "mock_sandbox", status: "failed", execution_order: 2, logs: "failed", error_summary: "err", started_at: new Date().toISOString(), finished_at: new Date().toISOString() }] }]), { status: 200 }));
    }
    return Promise.resolve(new Response("{}", { status: 200 }));
  });
}

describe("Phase 5 Deployment UI", () => {
  afterEach(() => { vi.restoreAllMocks(); localStorage.clear(); });

  it("renders environments with approval policy badges", async () => {
    mockPhase5Apis(); renderAt("/environments");
    expect(await screen.findByText("Deployment Environments")).toBeInTheDocument();
    expect((await screen.findAllByText("production")).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Approval Required")).toBeInTheDocument();
  });

  it("validates deployment targets on DeploymentTargetsPage", async () => {
    mockPhase5Apis(); renderAt("/targets");
    expect(await screen.findByText("prod-cluster-1")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Validate"));
    await waitFor(() => expect(screen.getByText(/validation: connected/i)).toBeInTheDocument());
  });

  it("warns requester against self-approval on ApprovalsPage", async () => {
    mockPhase5Apis(); renderAt("/approvals");
    expect(await screen.findByText("Deployment Approvals")).toBeInTheDocument();
    expect(await screen.findByText(/Another Admin or Owner must approve it/i)).toBeInTheDocument();
  });

  it("displays multi-target partial failure and redacted logs on DeploymentsPage", async () => {
    mockPhase5Apis(); renderAt("/deployments");
    expect(await screen.findByText("partially_succeeded")).toBeInTheDocument();
    expect(screen.getByText("node-1")).toBeInTheDocument();
    expect(screen.getByText("node-2")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Logs"));
    expect(await screen.findByText(/\[REDACTED\]/)).toBeInTheDocument();
  });
});
