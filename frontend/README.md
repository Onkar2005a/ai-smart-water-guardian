# Frontend

React, TypeScript and Vite application for AI Smart Water Guardian. Read `../docs/API_CONTRACT.md`, `../docs/DESIGN_SYSTEM.md` and `../PRODUCT.md` before changing shared flows.

## Development

```powershell
Copy-Item .env.example .env.local
npm ci
npm run dev
```

The default API URL is `http://localhost:8000/api/v1`; use `localhost` consistently so the readable CSRF cookie is sent to the expected origin. Keep populated environment files out of Git.

## Checks

```powershell
npm run typecheck
npm run lint
npm test -- --run
npm run build
```

First-run usage type, site draft, and connection preference are stored through the signed-in user's `/me/preferences/onboarding` API. Current backend site creation, membership, and device provisioning permissions remain authoritative; a saved onboarding preference does not create a site or grant a role. Simulation mode has no seeded readings.
