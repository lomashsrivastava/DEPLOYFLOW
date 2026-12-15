import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { GovernancePage } from "../pages/GovernancePage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ activeOrg: { id: "org-1", name: "Acme" } }),
}));

vi.mock("../api/client", () => ({
  apiRequest: vi.fn(async () => []),
}));

describe("Phase 16 Enterprise Governance UI", () => {
  it("renders governance page", async () => {
    render(
      <MemoryRouter>
        <GovernancePage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Enterprise Governance (OPA, Vault & OIDC)")).toBeInTheDocument();
  });
});
