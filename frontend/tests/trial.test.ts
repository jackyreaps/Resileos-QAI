import assert from "node:assert/strict";
import { test } from "node:test";

import { friendlyApiMessage, isTrialExhausted, TRIAL_FRIENDLY } from "../src/lib/trial";

test("trial exhaustion never keeps the raw count string", () => {
  assert.equal(isTrialExhausted(429, { detail: "Daily trial exceeded (20/20).", code: "trial_exhausted" }), true);
  assert.equal(friendlyApiMessage(429, { detail: "Daily trial exceeded (20/20)." }, "Daily trial exceeded (20/20)."), TRIAL_FRIENDLY);
  assert.equal(TRIAL_FRIENDLY.includes("20/20"), false);
});
