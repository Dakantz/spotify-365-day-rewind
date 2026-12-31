"""Worker side of the full-history import: resolve tracks, then insert plays.

1. **Resolve** every unique track of the upload to a ``songs.songid``:
   * records with a ``spotify:track:`` URI: URIs already in ``songs`` cost nothing, the rest
     are looked up one by one (``GET /tracks/{id}``, bounded concurrency) and created through
     :class:`~app.services.sync.SyncService` (same advisory-locked upserts as the sync job);
   * records without a URI (basic export): matched by (track name, artist name) against the
     database first, then via Spotify search ``track:"…" artist:"…"``; every unique pair is
     searched at most once per import.
2. **Insert** plays in time-ordered batches: a play is skipped when the user already has a play
   of the same song within ±90 s (synced or imported earlier), the rest is inserted with
   ``ON CONFLICT DO NOTHING``.

Failed lookups only make the affected plays "unresolved"; only an authorization failure
(the user revoked access) aborts the import.
"""

import asyncio
import bisect
import logging
import re
from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any, TypeGuard

import httpx
from redis.asyncio import Redis
from sqlalchemy import func, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_scope
from app.imports import store
from app.imports.parse import Record
from app.models import Artist, Play, Song, User
from app.services.spotify_session import refresh_user_token
from app.services.sync import SyncService
from app.spotify.catalog import Catalog
from app.spotify.client import SpotifyClient, SpotifyError

log = logging.getLogger(__name__)

DEDUPE_WINDOW = timedelta(seconds=90)
INSERT_BATCH = 1000
LOOKUP_CHUNK = 40  # track lookups / searches started together (client caps concurrency)
DB_CHUNK = 500
EPOCH = datetime(1970, 1, 1)

TrackKey = str | tuple[str, str]  # uri, or (artist lower, track lower)


AUTH_FAILED = "Spotify rejected the authorization – please log in again and retry the import."


class ImportAborted(Exception):
    """The import cannot continue (message is shown to the user)."""


def track_key(rec: Record) -> TrackKey:
    _, uri, track, artist = rec
    return uri if uri else ((artist or "").lower(), (track or "").lower())


def ms_to_dt(ms: int) -> datetime:
    """Epoch milliseconds -> naive UTC (the plays.time convention)."""
    return EPOCH + timedelta(milliseconds=ms)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def _search_term(s: str) -> str:
    return " ".join(s.replace('"', " ").split())


def pick_search_result(
    items: list[dict[str, Any]], track: str, artist: str
) -> dict[str, Any] | None:
    """Best search hit for (track, artist): exact title + artist, else artist match where one
    title is a prefix of the other ("Song" vs "Song - Remastered 2011")."""
    want_t, want_a = _norm(track), _norm(artist)
    candidates = [
        it
        for it in items
        if any(_norm(a.get("name") or "") == want_a for a in it.get("artists") or [])
    ]
    for it in candidates:
        if _norm(it.get("name") or "") == want_t:
            return it
    for it in candidates:
        name = _norm(it.get("name") or "")
        if name and (name.startswith(want_t) or want_t.startswith(name)):
            return it
    return None


def _valid_track(track: Any) -> TypeGuard[dict[str, Any]]:
    return (
        isinstance(track, dict)
        and str(track.get("uri", "")).startswith("spotify:track:")
        and not track.get("is_local")
        and bool(track.get("artists"))
        and bool((track["artists"][0] or {}).get("uri"))
        and bool((track.get("album") or {}).get("uri"))
    )


def _chunks[T](items: list[T], size: int) -> Iterable[list[T]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


class HistoryImporter:
    def __init__(
        self,
        session: AsyncSession,
        spotify: SpotifyClient,
        redis: Redis,
        import_id: str,
        catalog: Catalog | None = None,
    ) -> None:
        self.session = session
        self.spotify = spotify
        self.redis = redis
        self.import_id = import_id
        self.catalog = catalog
        self.sync = SyncService(session, spotify, catalog)
        self.songids: dict[TrackKey, int] = {}
        self.counts: dict[str, int] = {
            "tracks_total": 0,
            "tracks_resolved": 0,
            "tracks_unresolved": 0,
            "lookups_done": 0,
            "plays_processed": 0,
            "plays_imported": 0,
            "plays_existing": 0,
            "plays_unresolved": 0,
        }

    @property
    def new_songids(self) -> list[int]:
        return self.sync.new_songids

    async def _report(self, **extra: Any) -> None:
        await store.update(self.redis, self.import_id, **self.counts, **extra)

    # -- orchestration ----------------------------------------------------------------------
    async def run(self, userid: int, records: list[Record]) -> dict[str, int]:
        uris: list[str] = []
        names: dict[tuple[str, str], tuple[str, str]] = {}
        for rec in records:
            key = track_key(rec)
            if isinstance(key, str):
                uris.append(key)
            else:
                names.setdefault(key, (rec[3] or "", rec[2] or ""))
        uris = list(dict.fromkeys(uris))
        self.counts["tracks_total"] = len(uris) + len(names)
        await self._report(state="resolving")

        await self.resolve_uris(uris)
        await self.resolve_names(names)
        await self._report(state="importing")

        await self.insert_plays(userid, records)
        return dict(self.counts)

    def _resolved(self, key: TrackKey, songid: int | None) -> None:
        self.counts["lookups_done"] += 1
        if songid is None:
            self.counts["tracks_unresolved"] += 1
        else:
            self.songids[key] = songid
            self.counts["tracks_resolved"] += 1

    async def _ensure(self, track: dict[str, Any]) -> int:
        if self.catalog is not None:
            await self.catalog.remember_track(track)
        return await self.sync.ensure_song(track)

    async def _guarded[T](self, coro: Any) -> T | None:
        """Await a Spotify call; ``None`` on failure, abort on authorization errors."""
        try:
            return await coro
        except SpotifyError as e:
            if e.status == 401:  # still unauthorized after a token refresh
                raise ImportAborted(AUTH_FAILED) from e
            log.info("import %s: lookup failed: %s", self.import_id, e)
            return None

    # -- extended: by URI -------------------------------------------------------------------
    async def resolve_uris(self, uris: list[str]) -> None:
        missing: list[str] = []
        for chunk in _chunks(uris, DB_CHUNK):
            rows = await self.session.execute(
                select(Song.uri, func.min(Song.songid))
                .where(Song.uri.in_(chunk))
                .group_by(Song.uri)
            )
            known = {uri: sid for uri, sid in rows}
            for uri in chunk:
                if uri in known:
                    self._resolved(uri, known[uri])
                else:
                    missing.append(uri)
        await self._report()

        for chunk in _chunks(missing, LOOKUP_CHUNK):
            tracks = await asyncio.gather(*(self._guarded(self.spotify.track(u)) for u in chunk))
            for uri, track in zip(chunk, tracks, strict=True):
                # Spotify may relink to another uri; ensure_song keys the row by the returned one
                self._resolved(uri, await self._ensure(track) if _valid_track(track) else None)
            await self._report()

    # -- basic: by (artist, track) ----------------------------------------------------------
    async def resolve_names(self, names: dict[tuple[str, str], tuple[str, str]]) -> None:
        keys = list(names)
        missing: list[tuple[str, str]] = []
        for chunk in _chunks(keys, DB_CHUNK):
            stmt = (
                select(func.lower(Artist.name), func.lower(Song.name), func.min(Song.songid))
                .join(Artist, Artist.artistid == Song.artistid)
                .where(
                    tuple_(func.lower(Artist.name), func.lower(Song.name)).in_(
                        [tuple(k) for k in chunk]
                    )
                )
                .group_by(func.lower(Artist.name), func.lower(Song.name))
            )
            known = {(a, t): sid for a, t, sid in await self.session.execute(stmt)}
            for key in chunk:
                if key in known:
                    self._resolved(key, known[key])
                else:
                    missing.append(key)
        await self._report()

        for chunk in _chunks(missing, LOOKUP_CHUNK):
            results = await asyncio.gather(
                *(self._guarded(self._search(*names[key])) for key in chunk)
            )
            for key, track in zip(chunk, results, strict=True):
                self._resolved(key, await self._ensure(track) if _valid_track(track) else None)
            await self._report()

    async def _search(self, artist: str, track: str) -> dict[str, Any] | None:
        query = f'track:"{_search_term(track)}" artist:"{_search_term(artist)}"'
        return pick_search_result(await self.spotify.search_tracks(query), track, artist)

    # -- plays ------------------------------------------------------------------------------
    async def insert_plays(self, userid: int, records: list[Record]) -> None:
        ordered = sorted(records, key=lambda r: r[0])
        for batch in _chunks(ordered, INSERT_BATCH):
            rows: list[tuple[datetime, int]] = []
            for rec in batch:
                songid = self.songids.get(track_key(rec))
                if songid is None:
                    self.counts["plays_unresolved"] += 1
                else:
                    rows.append((ms_to_dt(rec[0]), songid))
            fresh = await self._without_existing(userid, rows)
            self.counts["plays_existing"] += len(rows) - len(fresh)
            if fresh:
                result = await self.session.execute(
                    insert(Play)
                    .values([{"time": t, "songid": s, "userid": userid} for t, s in fresh])
                    .on_conflict_do_nothing(index_elements=["time", "songid", "userid"])
                    .returning(Play.playid)
                )
                inserted = len(result.all())
                self.counts["plays_imported"] += inserted
                self.counts["plays_existing"] += len(fresh) - inserted
            await self.session.commit()
            self.counts["plays_processed"] += len(batch)
            await self._report()

    async def _without_existing(
        self, userid: int, rows: list[tuple[datetime, int]]
    ) -> list[tuple[datetime, int]]:
        """Drop rows that have a play of the same song by the user within ±90 s."""
        if not rows:
            return rows
        lo = min(t for t, _ in rows) - DEDUPE_WINDOW
        hi = max(t for t, _ in rows) + DEDUPE_WINDOW
        existing: dict[int, list[datetime]] = {}
        result = await self.session.execute(
            select(Play.songid, Play.time).where(
                Play.userid == userid,
                Play.time.between(lo, hi),
                Play.songid.in_({s for _, s in rows}),
            )
        )
        for songid, t in result:
            existing.setdefault(songid, []).append(t)
        for times in existing.values():
            times.sort()

        def near(t: datetime, times: list[datetime]) -> bool:
            i = bisect.bisect_left(times, t - DEDUPE_WINDOW)
            return i < len(times) and times[i] <= t + DEDUPE_WINDOW

        return [(t, s) for t, s in rows if not near(t, existing.get(s, []))]


# -- job entry point -----------------------------------------------------------------------------
def spotify_for_import(user: User, session: AsyncSession, http: httpx.AsyncClient) -> SpotifyClient:
    """Like :func:`spotify_for_user`, but concurrent 401s trigger a single token refresh and a
    failed refresh aborts the import."""
    lock = asyncio.Lock()

    async def on_unauthorized() -> str:
        stale = client.token
        async with lock:
            if client.token != stale:  # another lookup refreshed it meanwhile
                return client.token
            try:
                return await refresh_user_token(user, session, http)
            except SpotifyError as e:
                raise ImportAborted(AUTH_FAILED) from e

    client = SpotifyClient(user.token, http=http, on_unauthorized=on_unauthorized)
    return client


async def run_import(
    redis: Redis,
    import_id: str,
    http: httpx.AsyncClient,
    *,
    use_catalog: bool = True,
) -> HistoryImporter | None:
    """Run a queued import to completion; the status hash always ends ``done`` or ``failed``.

    Returns the importer (for its ``new_songids``) on success, otherwise ``None``.
    """
    status = await store.get(redis, import_id)
    if status is None:
        log.info("import %s: status expired", import_id)
        return None
    if status["state"] in ("done", "failed"):
        return None
    payload = await store.load_records(redis, import_id)
    if payload is None:
        await store.update(
            redis, import_id, state="failed", error="The upload expired – please upload again."
        )
        return None
    _, records = payload
    try:
        async with session_scope() as session:
            user = await session.get(User, status["userid"])
            if user is None:
                raise ImportAborted("User not found.")
            spotify = spotify_for_import(user, session, http)
            catalog = Catalog(redis, spotify) if use_catalog else None
            importer = HistoryImporter(session, spotify, redis, import_id, catalog)
            counts = await importer.run(user.userid, records)
    except ImportAborted as e:
        await store.update(redis, import_id, state="failed", error=str(e))
        return None
    except Exception:
        log.exception("import %s failed", import_id)
        await store.update(
            redis, import_id, state="failed", error="Unexpected error while importing."
        )
        return None
    await store.update(redis, import_id, state="done", **counts)
    await store.drop_records(redis, import_id)
    log.info("import %s done: %s", import_id, counts)
    return importer
