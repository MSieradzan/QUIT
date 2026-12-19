# quant-monitoring-web

React/TS/Vite/Tailwind dashboard for the quant monitoring stack (`design.md` §1, WP17).
Read-only: consumes `quant_monitoring.api`'s 6 routes (`design.md` §3.7) only — positions,
strategy/deployment status, P&L (`/strategies/{id}/metrics`), and alerts (`/risk/events`).

## Development

```
npm install
npm run dev
```

The dev server proxies `/api/*` to `http://localhost:8000` (`vite.config.ts`), so run the
FastAPI backend alongside it:

```
uv run quant-api
```

## Scripts

- `npm run dev` — Vite dev server with the API proxy.
- `npm run build` — type-check (`tsc -b`) + production build.
- `npm run lint` — `oxlint`.
- `npm run test` — `vitest` (component tests against mocked `fetch`; pass `-- --run` for a
  single non-watch run).
