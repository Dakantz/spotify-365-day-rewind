# 365 days of rewind

Self-hosted listening tracker for Spotify. It records everything you play, every few minutes,
and turns it into dashboards, a year-in-review story player, community leaderboards, taste
comparisons with friends and auto-refreshing playlists.

![Dashboard](docs/screenshots/dashboard-desktop.png)

## What's inside

| Part | Stack | Path |
|---|---|---|
| API | FastAPI, SQLAlchemy 2 (async, asyncpg), Pydantic v2 | `backend/app` |
| Jobs | arq (Redis) worker with cron: sync, token refresh, reports, playlists, audio analysis | `backend/app/jobs` |
| Database | PostgreSQL, schema identical to the legacy Prisma schema, Alembic migrations | `backend/alembic`, `backend/prisma` |
| Web app | Vue 3, Vite, TypeScript, Pinia, TanStack Query, hand-built SVG charts | `frontend/` |

### Features

- **Dashboard**: minutes, plays, artists, active days compared with the previous period, a
  listening timeline, top artists, tracks, albums and genres, recently played and now playing.
- **Rewind stories**: a full-screen story player for any year or the last 30 days.
  - Slides: top artist, top songs, genres, listening persona, peak day, streak, discoveries,
    on-repeat day.
  - Controls: tap or arrow keys to move, hold or space to pause, Esc to close.
- **Rhythm**: weekday × hour heatmap, a calendar heatmap of the year, and current and longest
  listening streaks.
- **Explore**: paginated top lists, newly discovered artists, on-repeat days, and facts such as
  explicit share and average track length.
- **Artist pages**: your history with one artist and your rank among public listeners.
- **Community**: global stats, leaderboards (also per artist), user search, public profiles
  and a *taste match* comparison.
- **Playlists**: generated playlists that can refresh daily, weekly or monthly.
  - Modes: Top, Upbeat, Chill, Blend with friends, Rediscover (forgotten favourites) and
    Recommendations.
- **Settings**: weekly or monthly email reports, public profile, data export (zip by email) and
  account deletion.

## Migrating from the Node/Prisma version

The new backend uses **the same database schema**: same tables, columns, types and constraint
names as `backend/prisma/schema.prisma`. `tests/test_schema_compat.py` checks this against the
DDL that Prisma itself generates (`backend/prisma/reference.sql`).

Point `DATABASE_URL` at your existing database and run `alembic upgrade head`. The baseline
migration detects the existing Prisma tables and adopts them unchanged. Later migrations only
**add** tables, for example `audio_features`. Sessions issued by the old backend stay valid if you
keep the same `JWT_SECRET`.

## Running it

### With Docker

```bash
cp backend/.env.example .env      # fill SPOTIFY_CLIENT_ID / SECRET, JWT_SECRET, SMTP_*
docker compose up --build         # http://localhost:8080
```

In the Spotify developer dashboard, register `http://localhost:8080/callback` as a redirect URI.
Use your public URL instead when you deploy.

### Local development

```bash
docker compose -f docker/dev/docker-compose.yml up -d   # postgres :5433, redis :6380

cd backend
uv sync
cp .env.example .env
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000        # API docs at :8000/docs
uv run arq app.jobs.worker.WorkerSettings               # job worker (second terminal)

cd ../frontend
npm install
npm run dev                                              # http://localhost:5173 (proxies /api)
VITE_MOCK=1 npm run dev                                  # UI with a built-in mock API, no backend
```

### Tests

```bash
cd backend && uv run pytest              # needs the dev postgres + redis
cd backend && uv run ruff check app tests
cd frontend && npm run lint && npm run typecheck && npm test && npm run test:e2e
```

## Code layout

```
backend/
  app/
    core/         settings, database, redis, JWT
    models/       SQLAlchemy models (mirror of the Prisma schema + new tables)
    schemas/      Pydantic API contract
    spotify/      Web API client, OAuth, artwork cache
    services/     business logic: stats, rewind, social, sync, playlists, reports, …
    api/          FastAPI routers and dependencies
    jobs/         arq worker, cron schedule, task wrappers
    audio/        audio feature estimation from 30 s previews (draft)
  alembic/        migrations (0001 = Prisma baseline)
  email-templates/
  tests/
frontend/
  src/
    api/          client + types generated from the OpenAPI spec (openapi.json)
    mocks/        mock API used by `VITE_MOCK=1` and e2e tests
    components/   ui, charts, stats, story, layout
    composables/  period, story player, count-up, …
    views/        pages
docs/             API reference, audio-features report, UX review, screenshots
```

See [docs/API.md](docs/API.md) for the HTTP API.

## A note on Spotify API limits

Spotify has restricted parts of its Web API for apps outside extended quota. In particular,
audio features, recommendations and track preview URLs are restricted. This app degrades
gracefully when they are missing:

- Artwork is looked up one item at a time and cached in Redis.
- *Recommendations* playlists fall back to *Rediscover*.
- The Upbeat and Chill filters use features estimated locally from 30-second previews
  (see [docs/audio-features.md](docs/audio-features.md)) when Spotify's own features are
  unavailable.
