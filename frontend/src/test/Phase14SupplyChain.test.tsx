import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { ArtifactTrustPage } from "../pages/ArtifactTrustPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ activeOrg: { id: "org-1", name: "Acme" } }),
}));

vi.mock("../api/client", () => ({
  apiRequest: vi.fn(async () => []),
}));

describe("Phase 14 Supply-Chain Security UI", () => {
  it("renders artifact trust page", async () => {
    render(
      <MemoryRouter>
        <ArtifactTrustPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Artifact Trust & Supply-Chain Provenance")).toBeInTheDocument();
  });
});
