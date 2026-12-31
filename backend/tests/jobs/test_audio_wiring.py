"""Audio-feature analysis is wired into the arq worker and queued from syncs and playlists."""

from datetime import timedelta
from typing import Any

import httpx
import pytest
import respx
from sqlalchemy.ext.asyncio import AsyncSession

from app.audio import tasks as audio_tasks
from app.core.config import get_settings
from app.core.redis import get_redis
from app.jobs import names, tasks, worker
from app.jobs.enqueue import queue_audio_analysis
from app.models import Playlist
from app.models.audio import AudioFeatures
from app.services.playlists import utcnow
from tests.conftest import auth_headers
from tests.factories import Factory

WEEK_MS = 7 * 24 * 3600 * 1000
UPBEAT = {"name": "Up", "timespan_ms": WEEK_MS, "filtering": "TOP_UPBEAT", "refreshEvery": "NEVER"}


@pytest.fixture
def audio_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "audio_analysis_enabled", False)


async def queued(redis: Any) -> list[tuple[str, tuple]]:
    return sorted((j.function, j.args) for j in await redis.queued_jobs())


# -- worker registration ----------------------------------------------------------------------
def test_audio_functions_registered() -> None:
    fns = {f.name: f for f in worker.build_functions()}
    assert fns[names.ANALYZE_SONG].coroutine is audio_tasks.analyze_song
    assert fns[names.ANALYZE_SONG].keep_result_s == 0
    assert fns[names.ANALYZE_PENDING].coroutine is worker.analyze_pending


def test_backlog_cron_follows_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    crons = {c.name: c for c in worker.build_cron_jobs()}
    assert crons["cron:analyze_pending"].minute == {7, 37}
    monkeypatch.setattr(get_settings(), "audio_analysis_enabled", False)
    assert "cron:analyze_pending" not in {c.name for c in worker.build_cron_jobs()}
    # still registered as a function so already-queued jobs can drain
    assert names.ANALYZE_SONG in {f.name for f in worker.build_functions()}


async def test_startup_creates_and_shutdown_closes_audio_executor() -> None:
    ctx: dict[str, Any] = {}
    await worker.startup(ctx)
    executor = ctx["audio_executor"]
    assert executor._max_workers == get_settings().audio_analysis_processes
    await worker.shutdown(ctx)
    assert executor._shutdown_thread


async def test_startup_without_audio(audio_off: None) -> None:
    ctx: dict[str, Any] = {}
    await worker.startup(ctx)
    assert "audio_executor" not in ctx
    await worker.shutdown(ctx)


async def test_backlog_uses_configured_batch(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, int] = {}

    async def fake(ctx: dict, limit: int = 50) -> dict:
        seen["limit"] = limit
        return {"analyzed": 0}

    monkeypatch.setattr(audio_tasks, "analyze_pending", fake)
    monkeypatch.setattr(get_settings(), "audio_analysis_batch", 123)
    await worker.analyze_pending({})
    assert seen["limit"] == 123
    await worker.analyze_pending({}, limit=5)  # queued by hand with an explicit limit
    assert seen["limit"] == 5


async def test_backlog_disabled(audio_off: None) -> None:
    assert await worker.analyze_pending({}) == {"analyzed": 0, "disabled": True}


# -- enqueue helper ---------------------------------------------------------------------------
async def test_queue_audio_analysis_dedupes() -> None:
    redis = await get_redis()
    assert await queue_audio_analysis(redis, [3, 1, 3]) == 2
    assert await queue_audio_analysis(redis, [1]) == 0  # already queued: same job id
    assert await queued(redis) == [(names.ANALYZE_SONG, (1,)), (names.ANALYZE_SONG, (3,))]


async def test_queue_audio_analysis_disabled(audio_off: None) -> None:
    redis = await get_redis()
    assert await queue_audio_analysis(redis, [1, 2]) == 0
    assert await queued(redis) == []


# -- playlists request analysis for songs they could not rank ---------------------------------
def mock_spotify_without_features(router: respx.MockRouter) -> None:
    router.get(url__regex=r".*/audio-features.*").mock(return_value=httpx.Response(403))
    router.get(url__regex=r".*/(tracks|albums)/.*").mock(return_value=httpx.Response(404))


async def test_upbeat_preview_queues_songs_without_features(
    client: httpx.AsyncClient,
    session: AsyncSession,
    factory: Factory,
    spotify_api: respx.MockRouter,
) -> None:
    me = await factory.user()
    known, unknown = await factory.song("Known"), await factory.song("Unknown")
    for song in (known, unknown):
        await factory.plays(me, song, [utcnow() - timedelta(hours=1)])
    session.add(
        AudioFeatures(
            songid=known.songid, energy=0.9, danceability=0.9, status="ok", analyzed_at=utcnow()
        )
    )
    await session.commit()
    mock_spotify_without_features(spotify_api)

    resp = await client.post("/api/playlists/preview", json=UPBEAT, headers=auth_headers(me))
    assert resp.status_code == 200
    assert await queued(await get_redis()) == [(names.ANALYZE_SONG, (unknown.songid,))]


async def test_plain_top_preview_queues_nothing(
    client: httpx.AsyncClient, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    me = await factory.user()
    song = await factory.song()
    await factory.plays(me, song, [utcnow() - timedelta(hours=1)])
    mock_spotify_without_features(spotify_api)

    body = {**UPBEAT, "filtering": "TOP"}
    resp = await client.post("/api/playlists/preview", json=body, headers=auth_headers(me))
    assert resp.status_code == 200
    assert await queued(await get_redis()) == []


async def test_refresh_job_queues_songs_without_features(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter, ctx: dict
) -> None:
    me = await factory.user()
    song = await factory.song()
    await factory.plays(me, song, [utcnow() - timedelta(hours=1)])
    row = Playlist(
        userid=me.userid,
        parameters={**UPBEAT, "mode": "TOP", "source": "PERSONAL", "refreshEvery": "DAILY"},
        uri="spotify:playlist:pl1",
        active=True,
    )
    session.add(row)
    await session.commit()
    mock_spotify_without_features(spotify_api)
    spotify_api.get("/me/playlists").mock(
        return_value=httpx.Response(200, json={"items": [{"uri": row.uri}], "next": None})
    )
    spotify_api.put(url__regex=r".*/playlists/pl1.*").mock(return_value=httpx.Response(200))

    assert await tasks.refresh_playlist(ctx, row.playlistid) is True
    assert (names.ANALYZE_SONG, (song.songid,)) in await queued(ctx["redis"])
