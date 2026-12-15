import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AppRoutes } from "../App";
import { AuthProvider } from "../context/AuthContext";
import { RepositoriesPlaceholder } from "../pages/PlaceholderPages";

function renderAt(initialRoute: string) {
  return render(
    <MemoryRouter initialEntries={[initialRoute]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>
  );
}

describe("DEPLOYFLOW Frontend Phase 1", () => {
  it("redirects unauthenticated users from protected route to /login", async () => {
    renderAt("/");
    await waitFor(() => {
      expect(screen.getByText(/Sign in to your account/i)).toBeInTheDocument();
    });
  });

  it("renders registration form and validates password length", async () => {
    renderAt("/register");
    expect(screen.getByText(/Create your account/i)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/Full name/i), { target: { value: "Jane Doe" } });
    fireEvent.change(screen.getByLabelText(/Work email/i), { target: { value: "jane@example.com" } });
    fireEvent.change(screen.getByLabelText(/Password/i), { target: { value: "short" } });
    fireEvent.submit(screen.getByRole("button", { name: /Create account/i }).closest("form")!);

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/at least 8 characters/i);
    });
  });

  it("displays API error on failed login", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: "Invalid email or password." }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      })
    );

    renderAt("/login");
    fireEvent.change(screen.getByLabelText(/Email address/i), { target: { value: "a@b.com" } });
    fireEvent.change(screen.getByLabelText(/Password/i), { target: { value: "wrongpass" } });
    fireEvent.click(screen.getByRole("button", { name: /Sign in/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/Invalid email or password/i);
    });
  });

  it("renders dashboard with real API data and sidebar navigation when authenticated", async () => {
    localStorage.setItem("deployflow_access_token", "fake-access");
    localStorage.setItem("deployflow_refresh_token", "fake-refresh");

    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/auth/me")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              id: "u1",
              email: "admin@deployflow.io",
              full_name: "Admin User",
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
                id: "org1",
                name: "Platform Core",
                slug: "platform-core",
                owner_id: "u1",
                created_at: new Date().toISOString(),
                role: "owner",
              },
            ]),
            { status: 200 }
          )
        );
      }
      if (url.includes("/dashboard")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              organization_id: "org1",
              organization_name: "Platform Core",
              member_count: 3,
              repository_count: 0,
              pipeline_count: 0,
              execution_count: 0,
              environment_count: 0,
              deployment_count: 0,
              recent_audit_events: [],
            }),
            { status: 200 }
          )
        );
      }
      return Promise.resolve(new Response("{}", { status: 404 }));
    });

    renderAt("/");

    await waitFor(() => {
      expect(screen.getByText(/Control Center/i)).toBeInTheDocument();
      expect(screen.getByText(/Overview for Platform Core/i)).toBeInTheDocument();
      expect(screen.getByText("3")).toBeInTheDocument();
    });

    expect(screen.getByRole("navigation", { name: /Main navigation/i })).toBeInTheDocument();
  });

  it("renders empty state for future-phase placeholder pages", () => {
    render(<RepositoriesPlaceholder />);
    expect(screen.getByText(/Repositories — Scheduled for Phase 2/i)).toBeInTheDocument();
  });
});
