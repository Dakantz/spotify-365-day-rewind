# HTTP API (v2)

All endpoints live under `/api`. Response/request shapes are the Pydantic models in
`backend/app/schemas/` (the source of truth; FastAPI also serves them at `/openapi.json` and
`/docs`). Auth: `Authorization: Bearer <jwt>` obtained from `POST /api/auth/callback`.

Common query params
- `from`, `to`: ISO-8601 datetimes. Default: the last 28 days up to now. Stored as naive UTC.
- `scope`: `me` (default) or `global` (all users, for community stats).
- `limit` (default 10, max 50), `offset` (default 0) for ranked lists.
- `tz`: IANA timezone used for day/hour bucketing where relevant (default `UTC`).

| Method | Path | Response | Notes |
|---|---|---|---|
| GET | `/health` | `{status}` | |
| GET | `/auth/login?redirect_uri=` | `LoginUrl` | Spotify authorize URL + state |
| POST | `/auth/callback` | `AuthResponse` | body `CallbackRequest`; creates/updates user, queues initial import |
| GET | `/me` | `Me` | |
| PATCH | `/me` | `Me` | body `MeUpdate` (reports, public profile) |
| POST | `/me/export` | `Message` | queues export job (zip by mail) |
| DELETE | `/me` | `Message` | queues deletion job |
| GET | `/me/now-playing` | `NowPlaying` | |
| GET | `/stats/summary` | `Summary` | from,to,scope |
| GET | `/stats/timeline?scale=day` | `Timeline` | from,to,scope,scale,tz |
| GET | `/stats/top/tracks` | `RankedTrack[]` | from,to,scope,limit,offset |
| GET | `/stats/top/artists` | `RankedArtist[]` | 〃 |
| GET | `/stats/top/albums` | `RankedAlbum[]` | 〃 |
| GET | `/stats/top/genres` | `RankedGenre[]` | 〃 |
| GET | `/stats/recent` | `RecentPlay[]` | limit, before (datetime) |
| GET | `/stats/rhythm` | `Rhythm` | from,to,scope,tz |
| GET | `/stats/calendar?year=` | `Calendar` | tz |
| GET | `/stats/streaks` | `Streaks` | tz |
| GET | `/stats/discoveries` | `Discoveries` | from,to,limit |
| GET | `/stats/repeats` | `RepeatDay[]` | from,to,limit,tz — most plays of one track within one day |
| GET | `/stats/artists/{artist_id}` | `ArtistDetail` | spotify artist id; from,to |
| GET | `/rewind/years` | `RewindPeriods` | |
| GET | `/rewind?year=2026` or `/rewind?from=&to=` | `Rewind` | story slides, tz |
| GET | `/leaderboard` | `LeaderboardEntry[]` | from,to,artist_id,limit (public users only) |
| GET | `/users/search?q=` | `PublicUser[]` | public users only |
| GET | `/users/{spotify_id}` | `PublicProfile` | 404 unless public or self |
| GET | `/compare/{spotify_id}` | `Comparison` | from,to; other user must be public |
| GET | `/artists/search?q=` | `ArtistRef[]` | artists known to the DB |
| GET | `/playlists` | `PlaylistOut[]` | |
| POST | `/playlists/preview` | `TrackRef[]` | body `PlaylistParams` |
| POST | `/playlists` | `PlaylistOut` | body `PlaylistParams`; creates on Spotify |
| POST | `/playlists/{id}/refresh` | `Message` | queues refresh |
| DELETE | `/playlists/{id}` | `Message` | deactivates auto-refresh |

Errors: standard FastAPI `{"detail": ...}` with 401 (not logged in), 404, 422.
