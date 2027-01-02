import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";

const root = join(process.cwd(), "..");
const doc = readFileSync(join(root, "docs/frontend-layers.md"), "utf8");
const e2eDir = join(process.cwd(), "e2e");

function e2eText(): string {
  const files: string[] = [];
  const walk = (dir: string) => {
    for (const name of readdirSync(dir, { withFileTypes: true })) {
      const path = join(dir, name.name);
      if (name.isDirectory()) walk(path);
      else if (name.name.endsWith(".ts")) files.push(readFileSync(path, "utf8"));
    }
  };
  walk(e2eDir);
  return files.join("\n");
}

test("every frontend layer row names a real file and Playwright test", () => {
  const rows = doc
    .split("\n")
    .filter((line) => line.startsWith("| L"))
    .map((line) => line.split("|").map((cell) => cell.trim()).filter(Boolean));
  assert.ok(rows.length >= 80, `expected a full checklist, got ${rows.length}`);
  const specs = e2eText();
  for (const row of rows) {
    const [layer, item, file, testName, , status] = row;
    assert.ok(layer && item && file && testName && status, `incomplete row: ${row.join(" | ")}`);
    assert.ok(status === "done" || status.startsWith("coming soon:") || status.startsWith("partial:"), `${item} needs done, partial, or coming soon with a reason`);
    const path = file.split(",")[0].trim();
    assert.ok(existsSync(join(root, path)), `${item} names missing file ${path}`);
    assert.ok(specs.includes(testName), `${item} names missing Playwright test ${testName}`);
  }
});
