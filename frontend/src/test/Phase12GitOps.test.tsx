import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { GitOpsPage } from "../pages/GitOpsPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ activeOrg: { id: "org-1", name: "Acme" } }),
}));

vi.mock("../api/client", () => ({
  apiRequest: vi.fn(async () => []),
}));

describe("Phase 12 GitOps UI", () => {
  it("renders GitOps applications page", async () => {
    render(
      <MemoryRouter>
        <GitOpsPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("GitOps Applications & Drift")).toBeInTheDocument();
  });
});
