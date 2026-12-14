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

First-run onboarding supports domestic site creation or an industrial provisioning request. The domestic account becomes `owner` only within its newly created site. Industrial requests do not grant site access until a global administrator approves them. Usage type never grants a global role. See `../docs/API_CONTRACT.md` for the contract.

## Application routes

The authenticated shell includes `/overview`, `/monitoring`, `/predictions`, `/purification`, `/devices`, `/reports`, `/alerts`, and `/settings`. Pages consume the FastAPI `/api/v1` endpoints through the centralized client and TanStack Query. The live update channel uses an authorized site WebSocket and refetches after reconnect.

The app shows explicit missing-data, empty-history, source-provenance, and `model_unavailable` states. It does not seed demonstration telemetry or claim drinking-water safety. Purification screens store treatment history and keep actuator controls disabled. Connect using `http://localhost:5173` to match the default local API CORS allowlist.

## Responsive review

The desktop, tablet, and mobile shell was reviewed at 360, 390, 768, 1024, 1440, and 1920 CSS-pixel widths. The dashboard includes an industrial operations variant while retaining site-scoped data and the same approved visual system. Review screenshots were displayed in the browser session; the reference image and logo are versioned in `../docs/design-references/`.

## Milestone 8.1

Home, Water Quality, Purification, Smart Insights, My Devices and History retain their original paths. Notifications use the bell. Settings and Administration use the account menu. Global administrators can access /technical. Each authenticated identity has its own query cache and transient UI. WebSocket origin follows VITE_API_BASE_URL unless VITE_WS_BASE_URL is explicitly set. Keep the API, WebSocket and frontend hostnames consistent for cookies. The backend must allow the exact frontend origin.

Run npm run typecheck, npm run lint, npm test -- --run and npm run build. See [verification notes](../docs/UX_REFINEMENT.md) for browser coverage and limitations.
