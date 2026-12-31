# Rewind frontend

Vue 3.5 + TypeScript (strict) + Vite, vue-router, Pinia, TanStack Query. No UI kit: the design
system lives in `src/styles/tokens.css` (custom properties, dark-first with a light theme) and
small components in `src/components/ui`. Charts are hand-built SVG/HTML.

## Scripts

| Command              | What it does                                                               |
| -------------------- | -------------------------------------------------------------------------- |
| `npm run dev`        | Vite dev server on :5173, proxies `/api` → `http://localhost:8000`         |
| `npm run dev:mock`   | Dev server with the in-browser mock API (`VITE_MOCK=1`), no backend needed |
| `npm run build`      | Type check + production build into `dist/`                                 |
| `npm run build:mock` | Mock-enabled build into `dist-mock/` (used by e2e)                         |
| `npm run preview`    | Serve `dist/`                                                              |
| `npm test`           | Vitest unit/component tests                                                |
| `npm run test:e2e`   | Builds the mock bundle and runs Playwright (desktop + 400px mobile)        |
| `npm run lint`       | ESLint (flat config) + Prettier check                                      |
| `npm run typecheck`  | `vue-tsc --build`                                                          |

Playwright uses the Chromium at `/opt/pw-browsers/chromium` when it exists (override with
`PW_CHROMIUM`). Screenshots from e2e go to `test-results/screens` (override with `SCREENS_DIR`).

## Layout

```
src/
  api/          types.ts (mirror of backend/app/schemas), client.ts (typed fetch client), token.ts
  mocks/        fixture catalogue, synthetic 2-year history, endpoint handlers (VITE_MOCK=1)
  stores/       auth, period, theme, toast (Pinia)
  composables/  usePeriod, useStats (queries), useMe, useStoryPlayer, useCountUp, …
  components/
    ui/         buttons, segmented control, dialog, switch, search box, WaveBackground, icons…
    charts/     timeline, bars, heatmaps, radial clock, calendar, match dial
    stats/      key figures, top lists, period switcher, now playing, …
    story/      StoryPlayer, progress, per-kind slides + themes
    playlists/  creation wizard
    layout/     top bar, bottom tabs, page hero, shells
  views/        one file per route
  styles/       tokens.css, base.css
  utils/        formatting, period ranges, chart maths, share card
e2e/            Playwright specs
```

## Docker

`Dockerfile` builds the SPA and serves it with nginx (`nginx.conf`): history fallback and
`/api` proxied to `backend:8000`.
