# Resileos app-layer frontend

Next.js App Router UI for Resileos. Cloudflare Pages serves a static export of this app. `landing/functions` still owns `/api/*`.

## Local

```bash
cd frontend
cp .env.example .env.local
# Set RESILEOS_PROXY_SECRET to the same value the Python API uses.
# Point PYTHON_API_URL at the FastAPI origin, for example http://127.0.0.1:8000
npm install
npm run dev
```

Signed-out visitors can open `/chat`, `/hubs`, `/studio`, `/kin`, and `/proof` without being sent to a login page.

## Checks

```bash
npm run typecheck
npm run lint
npm test
npm run test:unit
npm run build
npm run pages:build
npm run e2e
npm run lhci
```

Public docs are served at `/docs` from the same static export.
