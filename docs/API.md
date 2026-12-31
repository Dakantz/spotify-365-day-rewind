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
| POST | `/me/imports` | `ImportStatus` (202) | multipart `files` (1..100): Spotify export `.zip` and/or `.json`; see below |
| GET | `/me/imports` | `ImportStatus[]` | the user's imports of the last 7 days, newest first (max 20) |
| GET | `/me/imports/{id}` | `ImportStatus` | poll while `state` is `queued`/`resolving`/`importing`; 404 for others' ids |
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

## Full-history import

Background and semantics: [`full-history.md`](full-history.md). Upload the zip from Spotify's
"Download your data" page (extended streaming history or account data) or the
`Streaming_History_Audio_*.json` / `StreamingHistory_music_*.json` files themselves:

```
curl -H "Authorization: Bearer $JWT" -F files=@my_spotify_data.zip http://localhost:8000/api/me/imports
```

Responses of `POST /me/imports`:
- `202` + `ImportStatus` – `state` is `queued` (job enqueued), `done` (nothing that counts as a
  play, e.g. only podcasts) or `failed` (unreadable content; `error` says why, e.g. invalid JSON
  or no streaming history files in the zip).
- `409` another import of the user is still running, `413` more than 300 MB in total,
  `415` a file that is neither a zip archive nor JSON, `422` no `files` field.

`ImportStatus` (all counts are integers, timestamps naive UTC ISO strings):

```jsonc
{
  "id": "9f2c41d0a3b8e7f1",
  "state": "queued | resolving | importing | done | failed",
  "kind": "extended | basic | null",      // export format that is imported
  "error": null,                            // message for the user when failed
  "created_at": "...", "updated_at": "...", "finished_at": null,
  "files": ["Spotify Extended Streaming History/Streaming_History_Audio_2019-2021_0.json"],
  "ignored_files": ["…/Streaming_History_Video_2019-2024.json"],
  "entries": 51234,          // streams in the files
  "plays": 40211,            // streams counting as music plays (>= 30 s), deduplicated
  "skipped_short": 9800, "skipped_non_music": 1200, "skipped_invalid": 0, "duplicates": 23,
  "first_play": "2016-03-02T18:22:10", "last_play": "2026-11-30T21:03:44",
  "tracks_total": 8123, "tracks_resolved": 8001, "tracks_unresolved": 2, "lookups_done": 8003,
  "plays_processed": 12000, "plays_imported": 11850, "plays_existing": 140, "plays_unresolved": 10,
  "progress": 0.65           // 0..1 (resolving = first half, inserting = second half)
}
```

Errors: standard FastAPI `{"detail": ...}` with 401 (not logged in), 404, 422.
