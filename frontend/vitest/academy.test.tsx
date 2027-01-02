import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("@/components/chiron/AcademyKonvaLayers", () => ({
  AcademyKonvaLayers: () => <div>Konva layers</div>,
}));

import AcademyPage from "@/app/academy/page";

describe("Academy page", () => {
  it("loads a Soul and an available trial from mocked APIs", async () => {
    render(<AcademyPage />);
    expect(await screen.findByRole("heading", { name: "Chiron Academy" })).toBeInTheDocument();
    expect((await screen.findAllByText("Academy Guide")).length).toBeGreaterThan(0);
    expect(await screen.findByText("Ask a first question")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Start this trial" })).toBeEnabled();
  });
});
