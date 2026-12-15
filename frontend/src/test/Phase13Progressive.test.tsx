import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { ProgressiveDeliveryPage } from "../pages/ProgressiveDeliveryPage";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ activeOrg: { id: "org-1", name: "Acme" } }),
}));

vi.mock("../api/client", () => ({
  apiRequest: vi.fn(async () => []),
}));

describe("Phase 13 Progressive Delivery UI", () => {
  it("renders progressive delivery page", async () => {
    render(
      <MemoryRouter>
        <ProgressiveDeliveryPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Progressive Delivery")).toBeInTheDocument();
  });
});
