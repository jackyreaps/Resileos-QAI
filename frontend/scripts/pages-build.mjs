#!/usr/bin/env node
/**
 * Build the Next.js app as a static export for Cloudflare Pages.
 * App Router route handlers cannot ship in `output: "export"`, so they are
 * moved aside for this build. Live `/api/*` stays on landing/functions.
 * The docs search index is the exception: it is a pre-rendered static file.
 */
import { cpSync, existsSync, mkdirSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";

const frontendRoot = join(dirname(fileURLToPath(import.meta.url)), "..");
const repoRoot = join(frontendRoot, "..");
const apiDir = join(frontendRoot, "src", "app", "api");
const parkedApi = join(frontendRoot, "src", "app", "_api_runtime");
const searchDir = join(apiDir, "search");
const parkedSearch = join(parkedApi, "search");
const outDir = join(frontendRoot, "out");
const pagesDist = join(repoRoot, "landing", "dist");
const legacyPublic = join(repoRoot, "landing", "public");
const lockFile = join(frontendRoot, ".pages-build.lock");

function parkApi() {
  if (existsSync(parkedApi) && existsSync(apiDir) && existsSync(join(apiDir, "health"))) {
    rmSync(parkedApi, { recursive: true, force: true });
  }
  if (existsSync(apiDir) && existsSync(join(apiDir, "health"))) {
    if (existsSync(parkedApi)) rmSync(parkedApi, { recursive: true, force: true });
    renameSync(apiDir, parkedApi);
  }
  if (existsSync(parkedSearch)) {
    mkdirSync(apiDir, { recursive: true });
    cpSync(parkedSearch, searchDir, { recursive: true });
  }
}

function restoreApi() {
  if (!existsSync(parkedApi)) return;
  if (existsSync(apiDir)) rmSync(apiDir, { recursive: true, force: true });
  renameSync(parkedApi, apiDir);
}

if (existsSync(lockFile)) {
  console.error("pages:build is already running");
  process.exit(1);
}
writeFileSync(lockFile, String(process.pid));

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
  rmSync(lockFile, { force: true });
}

process.exit(status);
