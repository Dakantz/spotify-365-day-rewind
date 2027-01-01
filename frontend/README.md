# Rewind frontend

Vue 3.5 + TypeScript (strict) + Vite, vue-router, Pinia, TanStack Query. No UI kit: the design
system lives in `src/styles/tokens.css` (custom properties, dark-first with a light theme) and
small components in `src/components/ui`. Charts are hand-built SVG/HTML.

## Scripts

| Command                | What it does                                                               |
| ---------------------- | -------------------------------------------------------------------------- |
| `npm run dev`          | Vite dev server on :5173, proxies `/api` → `http://localhost:8000`         |
| `npm run dev:mock`     | Dev server with the in-browser mock API (`VITE_MOCK=1`), no backend needed |
| `npm run build`        | Type check + production build into `dist/`                                 |
| `npm run build:mock`   | Mock-enabled build into `dist-mock/` (used by e2e)                         |
| `npm run preview`      | Serve `dist/`                                                              |
| `npm test`             | Vitest unit/component tests                                                |
| `npm run test:e2e`     | Builds the mock bundle and runs Playwright (desktop + 400px mobile)        |
| `npm run lint`         | ESLint (flat config) + Prettier check                                      |
| `npm run typecheck`    | `vue-tsc --build`                                                          |
| `npm run api:generate` | Regenerate `src/api/schema.gen.ts` from `openapi.json`                     |
| `npm run api:check`    | Fail if `src/api/schema.gen.ts` is stale (CI)                              |

Playwright uses the Chromium at `/opt/pw-browsers/chromium` when it exists (override with
`PW_CHROMIUM`). Screenshots from e2e go to `test-results/screens` (override with `SCREENS_DIR`).

## API types are generated

The backend's OpenAPI spec is checked in as `openapi.json` (re-export it with
`cd backend && uv run python -m scripts.export_openapi`; a backend test fails when it is stale).

- `npm run api:generate` turns it into `src/api/schema.gen.ts` with
  [openapi-typescript](https://openapi-ts.dev) (formatted with Prettier; never edit by hand).
  `npm run api:check` fails when the generated file is out of date and runs in CI.
- `src/api/types.ts` gives the generated schemas the app's names
  (`TrackRef = components['schemas']['TrackRef']`, `PlaylistParams` = the request variant,
  `PlaylistParamsOut` = the response one) and derives unions (`Scale`, `Persona`, `SlideKind`,
  `SlideOf<K>`, `ImportState`) and query-param types (`RangeParams = QueryOf<'summary'>`, …)
  from the spec. Import types from there, not from the generated file.
- `src/api/client.ts` is an [openapi-fetch](https://openapi-ts.dev/openapi-fetch/) client:
  a wrong path, parameter, body or response field is a compile error. The `api` facade wraps
  each operation and throws `ApiError` (`status`, `detail`, `code`; a 422 `detail` is FastAPI's
  `ValidationError[]`, and `errorMessage()` shows its first `msg`). The multipart import upload
  goes through an XHR uploader (for progress) and is typed from the spec's 202 response.
- The mock API (`src/mocks/handlers.ts`) is a route table keyed by `"METHOD /api/path"` with one
  handler per operation; each handler's return type is the operation's 2xx schema, so a
  missing route or a fixture that drifts from the spec fails the type check.

After a backend API change: export the spec, `npm run api:generate`, `npm run typecheck`, and fix
what the compiler points at.

## Layout

```
src/
  api/          schema.gen.ts (generated), types.ts (aliases), client.ts (openapi-fetch), token.ts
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
