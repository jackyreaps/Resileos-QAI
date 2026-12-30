# Resileos app-layer frontend

Next.js App Router UI for Resileos. The existing `landing/` site stays the live public surface until a Workers preview is verified.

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
npm run build
```
