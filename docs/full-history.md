# Full listening history

The sync job only sees what Spotify's Web API exposes, so a new user's stats start on the day
they signed up. This page covers how a user's *whole* history can get in, and how the import
built for it behaves.

## What the Web API can and cannot do

| Endpoint | What it gives | Usable as history? |
|---|---|---|
| `GET /me/player/recently-played` | the last **50** played tracks (`limit` ≤ 50; `before`/`after` cursors only page inside that window; podcast episodes are not supported) | Only going forward. That is what the sync job polls every few minutes. |
| `GET /me/top/{artists,tracks}` (`user-top-read`) | rankings for `short_term` (~4 weeks), `medium_term` (~6 months) and `long_term` (~1 year), no timestamps or play counts | No. These are aggregates, not plays. We could use them as a "before you joined" hint, but they can't be turned into `plays` rows. |
| `GET /me/tracks`, playlists | saved tracks with `added_at` | No. Saving a track is not a play. |

Spotify's own apps show a longer history through private endpoints that aren't part of the
public API, so we don't use them. **No public API returns past plays beyond those 50 tracks.**

## The privacy data export ("Download your data")

GDPR and similar laws make Spotify hand out a user's data. A user requests it at
<https://www.spotify.com/account/privacy/> → *Download your data*, ticks a package and confirms
the e-mail. Spotify then mails a download link (the zip `my_spotify_data.zip`). The request
page says to expect it within a few days for account data and up to about 30 days for the
extended history; in practice it often arrives sooner. This can't be automated: there is no API
for requesting the export, and the user has to request and download it.

Field names below were checked against Spotify's support page
[Understanding my data](https://support.spotify.com/us/article/understanding-my-data/) and the
"ReadMeFirst" file that ships with the extended export.

### Extended streaming history (recommended)

The whole life of the account, music, podcasts, audiobooks and video. Files:
`Spotify Extended Streaming History/Streaming_History_Audio_<years>_<n>.json` (plus
`Streaming_History_Video_*.json`). Exports from before 2023 used `MyData/endsong_<n>.json`.
Each file is a JSON list of streams:

```json
{
  "ts": "2024-05-01T12:03:44Z",            // when the stream ENDED, UTC
  "platform": "android", "conn_country": "DE", "ip_addr": "…",
  "ms_played": 201733,
  "master_metadata_track_name": "Song", "master_metadata_album_artist_name": "Artist",
  "master_metadata_album_album_name": "Album",
  "spotify_track_uri": "spotify:track:6rqhFgbbKwnb9MLmUQDhG6",
  "episode_name": null, "episode_show_name": null, "spotify_episode_uri": null,
  "audiobook_title": null, "audiobook_uri": null, "audiobook_chapter_uri": null, "audiobook_chapter_title": null,
  "reason_start": "trackdone", "reason_end": "trackdone",
  "shuffle": false, "skipped": false, "offline": false, "offline_timestamp": 0,
  "incognito_mode": false
}
```

(`username`, `user_agent_decrypted` and `ip_addr` exist in some versions; we ignore them.)

### Account data: streaming history (fallback)

Only about the **last year**, with **no URIs**: `MyData/StreamingHistory_music_<n>.json`
(older exports: `StreamingHistory<n>.json`, with music and podcasts mixed together;
`StreamingHistory_podcast_<n>.json` is ignored):

```json
{ "endTime": "2024-05-01 12:03", "artistName": "Artist", "trackName": "Song", "msPlayed": 201733 }
```

`endTime` is the end of the stream in UTC, to the minute.

### Other sources (possible future importers)

* **Last.fm**: users who scrobbled have a complete history behind `user.getRecentTracks`
  (paged, 200 per page, needs an API key and the username). It gives artist, track and album
  names plus a UTC timestamp of when the track started. Importing it would mean fetching the
  pages in a job, then running it through the same name-based resolution as the basic format
  (`HistoryImporter.resolve_names`).
* **ListenBrainz**: also has a public listens API (with an optional `spotify_id`), so an
  importer would look much the same.
* stats.fm, Volt.fm and similar services also import the Spotify export, but they have no
  public API for reading it back.

## The import pipeline

```
browser ── POST /api/me/imports (multipart files) ──► API container
             parse_uploads() in a thread: zip/json → compact records
             Redis: import:{id} (status hash, 7 d), import:{id}:data (gzip JSON, 24 h),
                    imports:{userid} (list)
             arq enqueue import_history(import_id)  (_job_id = import:{id})
                                   │
                                   ▼
worker ─ HistoryImporter: resolve tracks → insert plays (progress → import:{id})
```

The API and the worker run in separate containers with no shared filesystem, so the parsed
upload goes through Redis. It is compact: 200k streams (130 MB of JSON) become about 3 MB of
gzip. Nothing is ever extracted to disk. Zip members are only matched by base name (so there's
no path traversal), each is read with a hard limit (256 MB per file, 1 GB in total, actual
bytes rather than the size the zip header claims, which guards against zip bombs), and a zip
may have at most 5 000 members. The whole upload is capped at 300 MB (checked against
`Content-Length` before the body is read, and again on the received files). A user can only
have one import running at a time.

### Semantics

* **What counts as a play**: music only, and only once `ms_played` reaches **30 000**
  (`MIN_MS_PLAYED`, the length Spotify uses before it counts a stream). Podcast episodes,
  audiobooks, video and entries with neither a URI nor names are skipped and counted. Private
  session streams (`incognito_mode`) are imported, because it's the user's own upload.
* **Time**: `plays.time` = the *end* timestamp (`ts` / `endTime`) as naive UTC. That matches what
  the sync job stores from `played_at`, which Spotify sets around the end of the stream.
* **Formats in one upload**: if extended files are present, any basic files are ignored (they
  are a subset without URIs) and listed in `ignored_files`.
* **Dedupe**:
  1. *Within the upload*: identical streams (same end time and URI, or the same names for
     basic) count once (`duplicates`). This covers overlapping exports uploaded together.
  2. *Against the database*: a record is skipped (`plays_existing`) if the user already has a
     play of the same song within **±90 s**. Synced plays and imported ones never agree on the
     exact time: `played_at` has milliseconds, `ts` has seconds, `endTime` only minutes.
  3. Inserts use `ON CONFLICT (time, songid, userid) DO NOTHING`, in batches of 1 000, one
     transaction per batch. Re-running or re-uploading the same export is harmless: it adds 0.
* **Resolving tracks to `songs`**:
  * *Extended*: unique URIs. Those already in `songs` cost no API call. The rest are fetched
    with `GET /tracks/{id}` (the client allows 8 requests at a time; 429 `Retry-After` is
    honoured), then created through `SyncService.ensure_song`, the same advisory-locked upserts
    the sync uses, including artist genres and the artwork cache. A relinked track is stored
    under the URI Spotify returns.
  * *Basic* (and extended entries without a URI): unique (artist, track) pairs. These are first
    matched case-insensitively against `songs` joined with `artists` (the primary artist).
    Pairs that don't match are searched once per import with `GET /search?type=track&q=track:"…"
    artist:"…"&limit=5`. The hit is taken only if an artist matches exactly and the title
    matches exactly or one title starts with the other ("Song" vs "Song - Remastered").
    Otherwise the pair stays unresolved.
  * A failed lookup (404, error after retries) only makes that track's plays `plays_unresolved`.
    Only an authorization failure aborts: still 401 after a token refresh, or a failed refresh
    (the user revoked access). The import then ends `failed` with a "log in again" message.
* The job uses the uploading user's token and refreshes it once on 401 (a lock makes sure
  concurrent lookups trigger only one refresh). Songs the import creates are queued for audio
  analysis like synced ones. The stats endpoints need no changes: imported rows are ordinary
  `plays`.

### Limits

* Resolution costs one API call per unknown track, plus one per new artist. A lifetime export
  with 20k unique unknown tracks takes 40k+ requests, which can mean a long run when Spotify
  rate-limits a development-mode app. The job timeout is 4 h. Tracks resolved in a run
  that times out are already stored, so running it again only does the remaining work. Progress
  is written after every 40 lookups and every 1 000 inserted plays.
* If arq retries a job after a worker crash, the import resumes from the start of the
  resolution, which is cheap because the songs already exist and the inserts are idempotent. If
  the job times out, its status stays at `importing`. An import that hasn't updated its status
  for 6 h counts as stale and no longer blocks a new upload.
* Name-based matching (basic format) is heuristic. Covers, live versions and tracks whose title
  differs between the export and the catalog may stay unresolved, and occasionally a different
  version of the track is picked. Old `StreamingHistory<n>.json` files mix in podcasts, which
  usually end up unresolved.
* The status and the payload live only in Redis: the status for 7 days, the payload for 24 h or
  until the import finishes. The plays themselves are of course permanent.
* Spotify's export can have gaps (users have reported missing months). We import what the files
  contain.
