import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AIIntelligencePage } from "../pages/AIIntelligencePage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ activeOrg: { id: "org-1", name: "Acme" } }),
}));

vi.mock("../api/client", () => ({
  apiRequest: vi.fn(async () => []),
}));

describe("Phase 18 AI DevOps Intelligence UI", () => {
  it("renders AI intelligence page", async () => {
    render(
      <MemoryRouter>
        <AIIntelligencePage />
      </MemoryRouter>
    );
    expect(await screen.findByText("AI DevOps Intelligence")).toBeInTheDocument();
  });
});
