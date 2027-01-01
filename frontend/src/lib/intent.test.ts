import { describe, expect, it } from "vitest";

import { routeIntent } from "./intent";

describe("routeIntent", () => {
  it("treats questions as ask", () => {
    expect(routeIntent("Where is Alice?")).toBe("ask");
  });

  it("treats URLs as crawl", () => {
    expect(routeIntent("https://example.com")).toBe("crawl");
  });

  it("treats note-like lines as learn", () => {
    expect(routeIntent("Alice works at Acme")).toBe("learn");
  });
});
