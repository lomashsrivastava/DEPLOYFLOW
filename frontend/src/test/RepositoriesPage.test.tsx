import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../context/AuthContext";

function renderRepositories(initialRoute = "/repositories") {
  localStorage.setItem("deployflow_access_token", "fake-access");
  localStorage.setItem("deployflow_refresh_token", "fake-refresh");

  return render(
    <MemoryRouter initialEntries={[initialRoute]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
}

function mockAuthenticatedApis(options?: { integrations?: unknown[]; repos?: unknown[] }) {
  const integrations = options?.integrations ?? [
    {
      id: "int-1",
      organization_id: "org-1",
      user_id: "u-1",
      github_user_id: 123,
      github_account_login: "octocat",
      avatar_url: null,
      token_scopes: "read:user repo",
      status: "connected",
      last_validated_at: new Date().toISOString(),
      last_error: null,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    },
  ];
  const repos = options?.repos ?? [
    {
      id: "repo-1",
      organization_id: "org-1",
      integration_id: "int-1",
      github_repo_id: 999,
      owner_login: "acme",
      name: "deploy-app",
      full_name: "acme/deploy-app",
      html_url: "https://github.com/acme/deploy-app",
      description: "Main deployment app",
      language: "Python",
      default_branch: "main",
      is_private: true,
      is_archived: false,
      is_active: true,
      pushed_at: new Date().toISOString(),
      sync_status: "synced",
      sync_error: null,
      webhook_id: 555,
      webhook_status: "registered",
      webhook_error: null,
      last_delivery_at: null,
      last_delivery_status: null,
      last_synced_at: new Date().toISOString(),
    },
  ];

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
    if (url.includes("/integrations/github?") && (!init || init.method === undefined || init.method === "GET")) {
      return Promise.resolve(new Response(JSON.stringify(integrations), { status: 200 }));
    }
    if (url.includes("/integrations/github/int-1?") && init?.method === "DELETE") {
      return Promise.resolve(new Response(null, { status: 204 }));
    }
    if (url.includes("/repositories/sync")) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            synced_count: 1,
            created_count: 0,
            updated_count: 1,
            archived_count: 0,
            inaccessible_count: 0,
            errors: [],
          }),
          { status: 200 }
        )
      );
    }
    if (url.includes("/repositories/repo-1/webhook")) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            repository_id: "repo-1",
            webhook_id: 555,
            webhook_status: "registered",
            webhook_error: null,
            last_delivery_at: null,
            last_delivery_status: null,
            callback_url_configured: true,
          }),
          { status: 200 }
        )
      );
    }
    if (url.includes("/repositories?")) {
      return Promise.resolve(
        new Response(
          JSON.stringify({ items: repos, total: repos.length, page: 1, per_page: 10 }),
          { status: 200 }
        )
      );
    }
    return Promise.resolve(new Response("{}", { status: 404 }));
  });
}

describe("DEPLOYFLOW Frontend Phase 2 — Repositories & GitHub", () => {
  it("displays connected GitHub integration, repository list, and OAuth success banner", async () => {
    mockAuthenticatedApis();
    renderRepositories("/repositories?github_status=connected&login=octocat");

    await waitFor(() => {
      expect(screen.getByText(/GitHub account octocat connected successfully/i)).toBeInTheDocument();
      expect(screen.getByText("@octocat")).toBeInTheDocument();
      expect(screen.getByText("acme/deploy-app")).toBeInTheDocument();
    });

    expect(screen.getByRole("button", { name: /Connect GitHub/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Sync Repositories/i })).toBeInTheDocument();
  });

  it("opens disconnect confirmation dialog and calls DELETE on confirm", async () => {
    const fetchSpy = mockAuthenticatedApis();
    renderRepositories();

    await waitFor(() => {
      expect(screen.getByText("@octocat")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Disconnect/i }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Confirm Disconnect/i }));
    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledWith(
        expect.stringContaining("/integrations/github/int-1"),
        expect.objectContaining({ method: "DELETE" })
      );
    });
  });

  it("inspects repository webhook status and triggers sync", async () => {
    mockAuthenticatedApis();
    renderRepositories();

    await waitFor(() => {
      expect(screen.getByText("acme/deploy-app")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Inspect/i }));
    await waitFor(() => {
      expect(screen.getByText(/Webhook Management/i)).toBeInTheDocument();
      expect(screen.getByText(/Hook ID: 555/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Sync Repositories/i }));
    await waitFor(() => {
      expect(screen.getByText(/Synced 1 repositories/i)).toBeInTheDocument();
    });
  });

  it("renders empty state when no repositories or integrations exist", async () => {
    mockAuthenticatedApis({ integrations: [], repos: [] });
    renderRepositories();

    await waitFor(() => {
      expect(screen.getByText(/No GitHub account connected/i)).toBeInTheDocument();
      expect(screen.getByText(/No repositories found/i)).toBeInTheDocument();
    });
  });
});
