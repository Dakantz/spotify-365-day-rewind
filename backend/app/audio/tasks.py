"""arq tasks: derive audio features for songs from 30 s preview clips.

Register in the worker settings::

    from app.audio.tasks import analyze_pending, analyze_song
    functions = [..., analyze_song, analyze_pending]
    cron_jobs = [..., cron(analyze_pending, minute={7, 37})]

``ctx["http"]`` must be an ``httpx.AsyncClient``. Optionally ``ctx["audio_executor"]`` may hold a
``concurrent.futures.ProcessPoolExecutor`` to run decoding/feature extraction in worker
processes; by default ``asyncio.to_thread`` is used (≈0.15 s CPU per clip, numpy releases the
GIL for most of it). Network and DB work stays on the event loop; DB sessions are short-lived
and never held across downloads.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any

import httpx
from sqlalchemy import and_, func, or_, select

from app.audio.decode import decode_audio
from app.audio.features import extract_features
from app.audio.preview import download_preview, resolve_preview
from app.audio.store import save_features, utcnow
from app.core.db import session_scope
from app.models import Artist, AudioFeatures, Play, Song, User
from app.spotify import SpotifyAuth, SpotifyClient, SpotifyError

log = logging.getLogger(__name__)

PENDING_CONCURRENCY = 3  # keeps us well below Deezer's ~50 req / 5 s
RETRY_ERRORS_AFTER_DAYS = 7
RETRY_NO_PREVIEW_AFTER_DAYS = 30


def analyze_bytes(data: bytes) -> dict[str, float]:
    """Decode + extract (CPU bound, sync). Top-level so it pickles for process pools."""
    return extract_features(decode_audio(data))


async def _run_cpu(ctx: dict[str, Any], data: bytes) -> dict[str, float]:
    executor = ctx.get("audio_executor")
    if executor is not None:
        return await asyncio.get_running_loop().run_in_executor(executor, analyze_bytes, data)
    return await asyncio.to_thread(analyze_bytes, data)


async def _spotify_client(http: httpx.AsyncClient) -> SpotifyClient | None:
    """Spotify client using any user's token (catalog lookups only), refreshing on 401."""
    async with session_scope() as session:
        user = await session.scalar(select(User).order_by(User.userid).limit(1))
    if user is None:
        return None
    userid, refresh_token = user.userid, user.refreshtoken
    lock = asyncio.Lock()
    client: SpotifyClient

    async def refresh() -> str:
        stale_token = client.token
        async with lock:
            if client.token != stale_token:  # another task already refreshed it
                return client.token
            data = await SpotifyAuth(http).refresh(refresh_token)
            async with session_scope() as session:
                row = await session.get(User, userid)
                if row is not None:
                    row.token = data["access_token"]
                    row.refreshtoken = data.get("refresh_token") or row.refreshtoken
            return data["access_token"]

    client = SpotifyClient(user.token, http=http, on_unauthorized=refresh)
    return client


async def _spotify_track(spotify: SpotifyClient | None, uri: str) -> dict[str, Any] | None:
    if spotify is None:
        return None
    try:
        return await spotify.track(uri)
    except (SpotifyError, httpx.HTTPError, KeyError) as e:
        log.info("spotify track lookup for %s failed: %s", uri, e)
        return None


async def _analyze(
    ctx: dict[str, Any], songid: int, spotify: SpotifyClient | None
) -> dict[str, Any]:
    http: httpx.AsyncClient = ctx["http"]
    async with session_scope() as session:
        row = (
            await session.execute(
                select(Song.uri, Song.name, Song.duration_ms, Artist.name)
                .join(Artist, Artist.artistid == Song.artistid)
                .where(Song.songid == songid)
            )
        ).first()
    if row is None:
        return {"songid": songid, "status": "missing"}
    uri, title, duration_ms, artist = row

    track = await _spotify_track(spotify, uri)
    preview = await resolve_preview(
        http, spotify_track=track, artist=artist, title=title, duration_ms=duration_ms
    )
    status, source, features = "no_preview", None, None
    if preview is not None:
        source = preview.source
        try:
            data = await download_preview(http, preview.url)
            features = await _run_cpu(ctx, data)
            status = "ok"
        except Exception as e:  # network, decode or analysis failure: record and move on
            log.warning("audio analysis for song %s failed: %s", songid, e)
            status = "error"

    async with session_scope() as session:
        await save_features(session, songid, status=status, source=source, features=features)
    return {"songid": songid, "status": status, "source": source, **(features or {})}


async def analyze_song(ctx: dict[str, Any], songid: int) -> dict[str, Any]:
    """Analyse one song's preview and upsert its ``audio_features`` row."""
    spotify = await _spotify_client(ctx["http"])
    return await _analyze(ctx, songid, spotify)


async def pending_songids(limit: int) -> list[int]:
    """Songs without (fresh) features, most played first."""
    now = utcnow()
    stale = or_(
        AudioFeatures.songid.is_(None),
        and_(
            AudioFeatures.status == "error",
            AudioFeatures.analyzed_at < now - timedelta(days=RETRY_ERRORS_AFTER_DAYS),
        ),
        and_(
            AudioFeatures.status == "no_preview",
            AudioFeatures.analyzed_at < now - timedelta(days=RETRY_NO_PREVIEW_AFTER_DAYS),
        ),
    )
    plays = select(Play.songid, func.count().label("n")).group_by(Play.songid).subquery()
    stmt = (
        select(Song.songid)
        .outerjoin(AudioFeatures, AudioFeatures.songid == Song.songid)
        .outerjoin(plays, plays.c.songid == Song.songid)
        .where(stale)
        .order_by(func.coalesce(plays.c.n, 0).desc(), Song.songid)
        .limit(limit)
    )
    async with session_scope() as session:
        return list(await session.scalars(stmt))


async def analyze_pending(ctx: dict[str, Any], limit: int = 50) -> dict[str, Any]:
    """Analyse up to ``limit`` songs that have no features yet (or whose retry is due)."""
    songids = await pending_songids(limit)
    if not songids:
        return {"analyzed": 0}
    spotify = await _spotify_client(ctx["http"])
    sem = asyncio.Semaphore(PENDING_CONCURRENCY)

    async def one(songid: int) -> str:
        async with sem:
            try:
                return (await _analyze(ctx, songid, spotify))["status"]
            except Exception:
                log.exception("analyze_song(%s) crashed", songid)
                return "crashed"

    statuses = await asyncio.gather(*(one(s) for s in songids))
    counts: dict[str, int] = {}
    for s in statuses:
        counts[s] = counts.get(s, 0) + 1
    log.info("audio analysis: %s", counts)
    return {"analyzed": len(songids), **counts}
