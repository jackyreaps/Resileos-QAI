#!/usr/bin/env bash
# Cloudflare Pages build for the Next.js app. Root directory stays `landing`
# so landing/functions keep serving /api/*. Output goes to landing/dist.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/frontend"
if [[ -f package-lock.json ]]; then
  npm ci
else
  npm install
fi
node scripts/pages-build.mjs
