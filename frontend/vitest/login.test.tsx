import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import LoginPage from "@/app/login/page";

describe("Login page", () => {
  it("asks for email and password", async () => {
    const user = userEvent.setup();
    render(<LoginPage />);
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    await user.type(screen.getByLabelText("Email"), "reader@example.com");
    await user.type(screen.getByLabelText("Password"), "not-a-real-password");
    expect(screen.getByRole("button", { name: "Sign in" })).toBeEnabled();
  });
});
