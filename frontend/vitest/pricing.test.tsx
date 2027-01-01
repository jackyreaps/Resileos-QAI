import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import PricingPage from "@/app/pricing/page";

describe("Pricing page", () => {
  it("shows plans and a checkout preview message", async () => {
    const user = userEvent.setup();
    render(<PricingPage />);
    expect(screen.getByRole("heading", { name: "Pricing" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Plus" })).toBeInTheDocument();
    await user.click(screen.getAllByRole("button", { name: "Checkout with Stripe" })[0]);
    expect(await screen.findByText(/not configured in this preview/i)).toBeInTheDocument();
  });
});
