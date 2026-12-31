import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const chat = readFileSync(new URL("../src/components/chat/chat-workspace.tsx", import.meta.url), "utf8");

test("Chat copy stays in plain English", () => {
  for (const jargon of [
    "Inspect Hops & Proof",
    "Doesn't know",
    "state_step",
    "Our search index has nothing",
    "Live Hub & Memory",
  ]) {
    assert.equal(chat.includes(jargon), false, jargon);
  }
  assert.equal(chat.includes(">LEARNED_STRUCTURAL<"), false);
  assert.equal(chat.includes("Saved fact"), true);
  for (const phrase of ["Save this", "Details", "From the web", "+ Learned", "Confirm", "Undo", "Forget"]) {
    assert.equal(chat.includes(phrase), true, phrase);
  }
});
