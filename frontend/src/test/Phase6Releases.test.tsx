import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { ReleasesPage } from "../pages/ReleasesPage";
import { RollbackPage } from "../pages/RollbackPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ activeOrg: { id: "org-1", name: "Acme" } }),
}));

vi.mock("../api/client", () => ({
  apiRequest: vi.fn(async () => []),
}));

describe("Phase 6 Releases & Rollback Pages", () => {
  it("renders releases page", async () => {
    render(
      <MemoryRouter>
        <ReleasesPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Releases")).toBeInTheDocument();
  });

  it("renders rollbacks page", async () => {
    render(
      <MemoryRouter>
        <RollbackPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Rollbacks")).toBeInTheDocument();
  });
});
