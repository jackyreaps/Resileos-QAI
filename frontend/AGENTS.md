<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

<!-- BEGIN:nextjs-agent-upgrade -->

## Next.js upgrade reminders

Upgrade reminders emitted by this project's installed Next.js CLI during `next dev` or `next build` are part of the `experimental.agentUpgrade` workflow. Follow these reminders' instructions while respecting user instructions declining upgrades.

<!-- END:nextjs-agent-upgrade -->

## Resileos frontend

- App Router UI lives in `src/app`. Public docs live in `content/docs` and render at `/docs`.
- Browser API calls go through same-origin `/api/*`. Pages Functions own those routes in production.
- Static export: `PAGES_STATIC_EXPORT=1` plus `scripts/pages-build.mjs`. Keep docs search as a static `/api/search` file.
- Tests: `npm test` (Node BFF + Vitest), `npm run e2e` (Playwright), `npm run lhci` (Lighthouse scores).
- Do not commit secrets. Use `.env.example` placeholders only.
