import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { PreviewEnvironmentsPage } from "../pages/PreviewEnvironmentsPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ activeOrg: { id: "org-1", name: "Acme" } }),
}));

vi.mock("../api/client", () => ({
  apiRequest: vi.fn(async () => []),
}));

describe("Phase 15 Preview Environments UI", () => {
  it("renders preview environments page", async () => {
    render(
      <MemoryRouter>
        <PreviewEnvironmentsPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Ephemeral Preview Environments")).toBeInTheDocument();
  });
});
