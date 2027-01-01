import { describe, expect, it } from "vitest";

import { plainToken, shortHash } from "./utils";

describe("plainToken", () => {
  it("strips world prefixes and underscores", () => {
    expect(plainToken("world:san_francisco")).toBe("san francisco");
  });
});

describe("shortHash", () => {
  it("keeps short values and trims long hashes", () => {
    expect(shortHash("abcd")).toBe("abcd");
    expect(shortHash("abcdefghijkl", 8)).toBe("abcdefgh");
  });
});
