import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../context/AuthContext";

function renderImages() {
  localStorage.setItem("deployflow_access_token", "fake-access");
  localStorage.setItem("deployflow_refresh_token", "fake-refresh");

  return render(
    <MemoryRouter initialEntries={["/images"]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
}

function mockImageApis() {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
    const url = typeof input === "string" ? input : input.toString();
    if (url.endsWith("/auth/me")) {
      return Promise.resolve(new Response(JSON.stringify({ id: "u-1", email: "admin@example.com", full_name: "Admin", is_active: true, is_superuser: false, created_at: new Date().toISOString() }), { status: 200 }));
    }
    if (url.endsWith("/organizations")) {
      return Promise.resolve(new Response(JSON.stringify([{ id: "org-1", name: "Acme Org", slug: "acme-org", owner_id: "u-1", created_at: new Date().toISOString(), role: "owner" }]), { status: 200 }));
    }
    if (url.includes("/registries/ghcr?")) {
      return Promise.resolve(new Response(JSON.stringify({ registry: "ghcr.io", configured: true, authenticated: true, account_login: "acme-bot", message: "GHCR token configured." }), { status: 200 }));
    }
    if (url.includes("/repositories?")) {
      return Promise.resolve(new Response(JSON.stringify({ items: [{ id: "repo-1", organization_id: "org-1", integration_id: "int-1", github_repo_id: 123, full_name: "acme/api", default_branch: "main", is_private: true, is_archived: false, sync_status: "synced" }], total: 1, page: 1, per_page: 100 }), { status: 200 }));
    }
    if (url.includes("/images/img-1/sbom")) {
      return Promise.resolve(new Response(JSON.stringify({ sbom_json: { spdxVersion: "SPDX-2.3", packages: [] } }), { status: 200 }));
    }
    if (url.includes("/images/img-1/scan")) {
      return Promise.resolve(new Response(JSON.stringify({ vulnerability_status: "pending", scans: [] }), { status: 200 }));
    }
    if (url.includes("/images?")) {
      return Promise.resolve(new Response(JSON.stringify([{ id: "img-1", organization_id: "org-1", repository_id: "repo-1", image_name: "acme/api", tag: "sha-" + "a".repeat(40), commit_sha: "a".repeat(40), digest: "sha256:" + "b".repeat(64), registry: "ghcr.io", build_status: "verified", dockerfile_path: "Dockerfile", context_path: ".", target_stage: null, platform: "linux/amd64", additional_tags_json: [], canonical_ref: "ghcr.io/acme/api@sha256:" + "b".repeat(64), digest_verified: true, size_bytes: 2048, vulnerability_status: "pending", error_summary: null, sbom_format: "spdx-json", sbom_tool: "syft", sbom_tool_version: "1.0.0", sbom_generated_at: new Date().toISOString(), created_at: new Date().toISOString() }]), { status: 200 }));
    }
    return Promise.resolve(new Response("{}", { status: 200 }));
  });
}

describe("DEPLOYFLOW Frontend Phase 4 — Docker Builds & Images", () => {
  afterEach(() => { vi.restoreAllMocks(); localStorage.clear(); });

  it("renders GHCR status, image inventory, and inspects canonical digest & SBOM", async () => {
    mockImageApis();
    renderImages();
    expect(await screen.findByText(/acme\/api/)).toBeInTheDocument();
    expect(screen.getAllByText(/verified/i).length).toBeGreaterThan(0);
    fireEvent.click(screen.getByText("Inspect"));
    expect(await screen.findByText(/SPDX-2\.3/)).toBeInTheDocument();
  });
});
