#!/usr/bin/env node
/**
 * Build the Next.js app as a static export for Cloudflare Pages.
 * App Router route handlers cannot ship in `output: "export"`, so they are
 * moved aside for this build. Live `/api/*` stays on landing/functions.
 */
import { cpSync, existsSync, mkdirSync, renameSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";

const frontendRoot = join(dirname(fileURLToPath(import.meta.url)), "..");
const repoRoot = join(frontendRoot, "..");
const apiDir = join(frontendRoot, "src", "app", "api");
const parkedApi = join(frontendRoot, "src", "app", "_api_runtime");
const outDir = join(frontendRoot, "out");
const pagesDist = join(repoRoot, "landing", "dist");
const legacyPublic = join(repoRoot, "landing", "public");

function parkApi() {
  if (existsSync(parkedApi)) rmSync(parkedApi, { recursive: true, force: true });
  if (existsSync(apiDir)) renameSync(apiDir, parkedApi);
}

function restoreApi() {
  if (existsSync(apiDir) && existsSync(parkedApi)) {
    rmSync(apiDir, { recursive: true, force: true });
  }
  if (existsSync(parkedApi)) renameSync(parkedApi, apiDir);
}

parkApi();
let status = 1;
try {
  const result = spawnSync("npm", ["run", "build"], {
    cwd: frontendRoot,
    stdio: "inherit",
    env: { ...process.env, PAGES_STATIC_EXPORT: "1" },
  });
  status = result.status ?? 1;
  if (status === 0) {
    rmSync(pagesDist, { recursive: true, force: true });
    mkdirSync(pagesDist, { recursive: true });
    // Keep old landing HTML, assets, and admin pages, then let the Next export win on shared routes.
    if (existsSync(legacyPublic)) cpSync(legacyPublic, pagesDist, { recursive: true });
    cpSync(outDir, pagesDist, { recursive: true });
  }
} finally {
  restoreApi();
}

process.exit(status);
