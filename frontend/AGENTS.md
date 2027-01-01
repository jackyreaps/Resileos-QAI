# Frontend agent notes

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

## Resileos frontend

- App Router UI lives in `src/app`. Public docs live in `content/docs` and render at `/docs`.
- Browser API calls go through same-origin `/api/*`. Pages Functions own those routes in production.
- Static export: `PAGES_STATIC_EXPORT=1` plus `scripts/pages-build.mjs`. Keep docs search as a static `/api/search` file.
- Tests: `npm test` (Node BFF + Vitest), `npm run e2e` (Playwright), `npm run lhci` (Lighthouse scores).
- Do not commit secrets. Use `.env.example` placeholders only.
- Keep existing routes, Pages Functions, Stripe, auth, and proxy paths.
- Heavy shaders stay lazy, one active shader per view, with CSS fallbacks on phones and when reduced motion is on.
- Cinema tools from Packet 9 plug into the per-app tool dock through `CinemaToolDock`.
- Optional transitions.dev skill: page changes can use the View Transitions helper in `lib/view-transition.ts`.
- Whisper setup: `node scripts/setup-whisper.mjs` places same-origin `/wasm/stream.wasm` and `/models/base.en.q5_1.bin` when those files are available.
