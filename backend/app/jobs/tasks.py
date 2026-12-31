"""arq task functions: thin wrappers that open a DB session and call the services.

Every task takes arq's ``ctx`` dict, which the worker fills on startup with ``http`` (a shared
``httpx.AsyncClient``), ``mailer`` and arq's own ``redis`` (an ``ArqRedis`` pool, also used as
the artwork cache).
"""

import asyncio
import logging
import shutil
import tempfile
from pathlib import Path
from typing import Any

import httpx
from arq.connections import ArqRedis
from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import session_scope
from app.imports.service import run_import
from app.jobs import names
from app.jobs.enqueue import queue_audio_analysis
from app.models import Playlist, User
from app.services import deletion, export, playlists, reports
from app.services.mailer import Mailer
from app.services.spotify_session import refresh_user_token, spotify_for_user
from app.services.sync import SyncService
from app.spotify.catalog import Catalog
from app.spotify.client import SpotifyClient, SpotifyError

log = logging.getLogger(__name__)

Ctx = dict[str, Any]


def _http(ctx: Ctx) -> httpx.AsyncClient:
    if "http" not in ctx:
        ctx["http"] = httpx.AsyncClient(timeout=20)
    return ctx["http"]


def _mailer(ctx: Ctx) -> Mailer:
    if "mailer" not in ctx:
        ctx["mailer"] = Mailer()
    return ctx["mailer"]


def _catalog(ctx: Ctx, spotify: SpotifyClient | None = None) -> Catalog | None:
    redis = ctx.get("redis")
    return Catalog(redis, spotify) if redis is not None else None


def _redis(ctx: Ctx) -> ArqRedis:
    return ctx["redis"]


# -- listening history -----------------------------------------------------------------------
async def _sync(ctx: Ctx, userid: int, *, initial: bool) -> int:
    async with session_scope() as session:
        user = await session.get(User, userid)
        if user is None:
            log.info("sync: user %s not found", userid)
            return 0
        spotify = spotify_for_user(user, session, _http(ctx))
        service = SyncService(session, spotify, _catalog(ctx, spotify))
        try:
            added = await (service.init_user(userid) if initial else service.sync_user(userid))
        except SpotifyError as e:
            log.warning("sync of user %s failed: %s", userid, e)
            added = 0
    await _queue_analysis(ctx, service.new_songids)
    return added


async def _queue_analysis(ctx: Ctx, songids: list[int]) -> None:
    """Queue audio analysis for songs a sync/import just created."""
    if songids:
        await queue_audio_analysis(_redis(ctx), songids)


async def init_user(ctx: Ctx, userid: int) -> int:
    return await _sync(ctx, userid, initial=True)


async def sync_user(ctx: Ctx, userid: int) -> int:
    return await _sync(ctx, userid, initial=False)


async def sync_all(ctx: Ctx) -> int:
    """Cron: queue an incremental sync per user. The fixed job id means a user whose previous
    sync is still queued/running is skipped instead of piling up jobs."""
    async with session_scope() as session:
        userids = (await session.execute(select(User.userid))).scalars().all()
    queued = 0
    for userid in userids:
        job = await _redis(ctx).enqueue_job(names.SYNC_USER, userid, _job_id=f"sync:{userid}")
        queued += job is not None
    return queued


async def refresh_tokens(ctx: Ctx) -> int:
    """Cron: refresh every user's access token proactively; returns how many succeeded."""
    async with session_scope() as session:
        userids = (await session.execute(select(User.userid))).scalars().all()
    ok = 0
    for userid in userids:
        async with session_scope() as session:
            user = await session.get(User, userid)
            if user is None:
                continue
            try:
                await refresh_user_token(user, session, _http(ctx))
                ok += 1
            except SpotifyError as e:  # e.g. invalid_grant: the user revoked access
                log.warning("token refresh for user %s failed: %s", userid, e)
    return ok


async def import_history(ctx: Ctx, import_id: str) -> int:
    """Import an uploaded privacy-data export (see app/imports); returns new plays."""
    importer = await run_import(_redis(ctx), import_id, _http(ctx))
    if importer is None:
        return 0
    await _queue_analysis(ctx, importer.new_songids)
    return importer.counts["plays_imported"]


# -- playlists -------------------------------------------------------------------------------
async def refresh_playlist(ctx: Ctx, playlistid: int) -> bool:
    async with session_scope() as session:
        row = await session.get(Playlist, playlistid)
        if row is None or not row.active:
            log.info("playlist %s missing or inactive", playlistid)
            return False
        user = await session.get(User, row.userid)
        assert user is not None
        spotify = spotify_for_user(user, session, _http(ctx))
        service = playlists.PlaylistService(
            session, user, spotify, catalog=_catalog(ctx, spotify), http=_http(ctx)
        )
        refreshed = await service.refresh(row)
    await _queue_analysis(ctx, service.missing_features)
    return refreshed


async def refresh_due_playlists(ctx: Ctx) -> int:
    """Cron: queue a refresh for every active playlist whose interval has elapsed."""
    async with session_scope() as session:
        due = [p.playlistid for p in await playlists.due_playlists(session)]
    for pid in due:
        await _redis(ctx).enqueue_job(names.REFRESH_PLAYLIST, pid, _job_id=f"playlist:{pid}")
    return len(due)


# -- mails -----------------------------------------------------------------------------------
async def _reports(ctx: Ctx, resolution: reports.Resolution) -> int:
    async with session_scope() as session:
        return await reports.send_reports(
            session, _mailer(ctx), resolution, playlists.utcnow(), _catalog(ctx)
        )


async def weekly_reports(ctx: Ctx) -> int:
    return await _reports(ctx, "weekly")


async def monthly_reports(ctx: Ctx) -> int:
    return await _reports(ctx, "monthly")


def _make_workdir(userid: int) -> str:
    base = Path(get_settings().export_dir)
    base.mkdir(parents=True, exist_ok=True)
    return tempfile.mkdtemp(prefix=f"export-{userid}-", dir=base)


async def export_user(ctx: Ctx, userid: int) -> bool:
    workdir = Path(await asyncio.to_thread(_make_workdir, userid))
    try:
        async with session_scope() as session:
            user = await session.get(User, userid)
            if user is None:
                log.info("export: user %s not found", userid)
                return False
            archive = await export.build_export(session, user, workdir)
        await _mailer(ctx).send(
            user.name,
            user.email,
            "[365 days of rewind] Export of your activity",
            "export.html",
            {"user": {"name": user.name}},
            attachments=[archive],
        )
        return True
    finally:
        await asyncio.to_thread(shutil.rmtree, workdir, True)


async def delete_user(ctx: Ctx, userid: int) -> bool:
    async with session_scope() as session:
        user = await session.get(User, userid)
        if user is None:
            log.info("delete: user %s not found", userid)
            return False
        name, email = user.name, user.email
        lifetime = await deletion.delete_user(session, user)
    await _mailer(ctx).send(
        name,
        email,
        "[365 days of rewind] Deletion :(",
        "deletion.html",
        {"user": {"name": name}, "stats": {"plays": lifetime.plays, "minutes": lifetime.minutes}},
    )
    return True
