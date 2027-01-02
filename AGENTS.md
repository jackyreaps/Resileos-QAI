<!-- BEGIN:nextjs-agent-rules -->
This repo includes a Next.js 16 app in `frontend/`. APIs, conventions, and file structure may differ from older training data. Read `frontend/node_modules/next/dist/docs/` before writing Next.js code.
<!-- END:nextjs-agent-rules -->

# Resileos agent guide

Resileos stores facts and answers from those facts. The live site is a Next.js static export on Cloudflare Pages. `landing/functions` owns `/api/*`. The Python API stays behind that proxy.

## Layout

- `frontend/` — Next.js app, docs at `/docs`, Vitest, Playwright, Lighthouse
- `landing/functions/` — Pages Functions for session, checkout, and the Python proxy
- `app.py` / `src/` — Python fact engine and API
- `docs/` — research and operations notes, not the public `/docs` site

## Rules

- Never call the Python API from the browser. Use `/api/session/v1/...` or the other Pages routes.
- Do not commit secrets. `.mcp.json` and env examples use placeholders only.
- Keep Cloudflare Pages static export working. `frontend/scripts/pages-build.mjs` parks App Router API routes, except docs search.
- Public docs live in `frontend/content/docs`. Write in plain language and link into the live app.
- Existing frontend Node tests stay in `frontend/tests`. Vitest lives under `src/` and `frontend/vitest`.
- Playwright journeys use stable routes: `/`, `/chat`, `/studio`, `/academy`, `/pricing`, `/login`, `/docs`.
- The concurrent spatial home work must keep those routes. Prefer roles and labels over brittle selectors.
- React Compiler is on. Do not add `useMemo` / `useCallback` / `React.memo` unless a measured bug needs it.
- Tailwind v4: no config file. Theme tokens live in `frontend/src/app/globals.css`.
- Free or already-configured providers only. Do not add paid keys to the repo.

## Checks

```bash
cd frontend
npm run typecheck
npm run lint
npm test
npm run pages:build
```

Python: `pytest -q` from the repo root.
