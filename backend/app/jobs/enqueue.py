"""Helpers to queue jobs from anywhere (API routes, other jobs)."""

from collections.abc import Iterable

from arq.connections import ArqRedis

from app.core.config import get_settings
from app.jobs import names


async def queue_audio_analysis(redis: ArqRedis, songids: Iterable[int]) -> int:
    """Queue ``analyze_song`` for each song; returns how many were newly queued.

    The fixed job id ``analyze:{songid}`` (with ``keep_result=0`` on the worker side) means a
    song that is already queued or being analysed is not queued twice.
    """
    if not get_settings().audio_analysis_enabled:
        return 0
    queued = 0
    for sid in dict.fromkeys(songids):
        job = await redis.enqueue_job(names.ANALYZE_SONG, sid, _job_id=f"analyze:{sid}")
        queued += job is not None
    return queued
