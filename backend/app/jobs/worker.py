"""arq worker: ``uv run arq app.jobs.worker.WorkerSettings``.

Registers a function for every name in :mod:`app.jobs.names` plus the cron schedule:

* incremental sync of every user every ``SYNC_INTERVAL_MINUTES`` (default 5)
* proactive token refresh, hourly
* weekly report (Sunday 08:05 UTC) and monthly report (1st, 08:05 UTC)
* refresh of due auto-refresh playlists, daily
* audio-feature backlog twice an hour (unless ``AUDIO_ANALYSIS_ENABLED=false``); new songs from
  syncs, imports and Upbeat/Chill playlists are also queued individually (``analyze_song``)
"""

import logging
from concurrent.futures import ProcessPoolExecutor
from typing import Any, ClassVar

import httpx
from arq import cron, func
from arq.cron import CronJob
from arq.worker import Function

from app.audio import tasks as audio_tasks
from app.core.config import get_settings
from app.core.db import dispose_engine
from app.core.redis import redis_settings
from app.jobs import names, tasks
from app.services.mailer import Mailer

log = logging.getLogger(__name__)


def _every(minutes: int) -> set[int]:
    minutes = max(1, min(minutes, 60))
    return set(range(0, 60, minutes))


def build_functions() -> list[Function]:
    fns = [
        func(tasks.init_user, name=names.INIT_USER, keep_result=0, timeout=30 * 60),
        # keep_result=0 frees the fixed job id (sync:{userid}) as soon as a run finishes
        func(tasks.sync_user, name=names.SYNC_USER, keep_result=0, timeout=10 * 60),
        func(tasks.export_user, name=names.EXPORT_USER, timeout=30 * 60),
        func(tasks.delete_user, name=names.DELETE_USER, timeout=30 * 60),
        func(tasks.refresh_playlist, name=names.REFRESH_PLAYLIST, keep_result=0),
        # lifetime exports can hold tens of thousands of unique tracks to look up
        func(tasks.import_history, name=names.IMPORT_HISTORY, keep_result=0, timeout=4 * 3600),
    ]
    # Audio analysis is always registered (so queued jobs never hit "function not found");
    # AUDIO_ANALYSIS_ENABLED only controls whether new work is queued and the cron runs.
    fns += [
        # keep_result=0 frees analyze:{songid} so a song can be re-queued after a retry delay
        func(audio_tasks.analyze_song, name=names.ANALYZE_SONG, keep_result=0, timeout=5 * 60),
        func(analyze_pending, name=names.ANALYZE_PENDING, keep_result=0, timeout=29 * 60),
    ]
    return fns


def build_cron_jobs() -> list[CronJob]:
    jobs = [
        cron(
            tasks.sync_all,
            minute=_every(get_settings().sync_interval_minutes),
            run_at_startup=True,
            unique=True,
        ),
        cron(tasks.refresh_tokens, minute=17, unique=True),
        cron(tasks.weekly_reports, weekday="sun", hour=8, minute=5, unique=True),
        cron(tasks.monthly_reports, day=1, hour=8, minute=5, unique=True),
        cron(tasks.refresh_due_playlists, hour=4, minute=20, unique=True),
    ]
    if get_settings().audio_analysis_enabled:
        jobs.append(cron(analyze_pending, minute={7, 37}, unique=True, timeout=29 * 60))
    return jobs


async def analyze_pending(ctx: dict[str, Any], limit: int | None = None) -> dict[str, Any]:
    """Backlog run over songs without audio features (cron, or queued by hand with a limit).

    arq cron jobs take no kwargs, hence the wrapper that fills in the configured batch size.
    """
    if not get_settings().audio_analysis_enabled:
        return {"analyzed": 0, "disabled": True}
    return await audio_tasks.analyze_pending(
        ctx, limit=limit or get_settings().audio_analysis_batch
    )


def _configure_app_logging() -> None:
    """arq configures its own logger; give ``app.*`` loggers a handler too (without
    touching the root logger, which would print arq's lines twice)."""
    app_log = logging.getLogger("app")
    if not app_log.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        app_log.addHandler(handler)
        app_log.setLevel(logging.INFO)


async def startup(ctx: dict[str, Any]) -> None:
    _configure_app_logging()
    ctx["http"] = httpx.AsyncClient(timeout=20)
    ctx["mailer"] = Mailer()
    settings = get_settings()
    if settings.audio_analysis_enabled and settings.audio_analysis_processes > 0:
        # decoding + feature extraction is CPU-bound: keep it off the event loop
        ctx["audio_executor"] = ProcessPoolExecutor(max_workers=settings.audio_analysis_processes)
    log.info("worker started")


async def shutdown(ctx: dict[str, Any]) -> None:
    await ctx["http"].aclose()
    if (executor := ctx.get("audio_executor")) is not None:
        executor.shutdown(wait=False, cancel_futures=True)
    await dispose_engine()


class WorkerSettings:
    functions: ClassVar[list[Function]] = build_functions()
    cron_jobs: ClassVar[list[CronJob]] = build_cron_jobs()
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = redis_settings()
    max_jobs = 10
    job_timeout = 15 * 60
