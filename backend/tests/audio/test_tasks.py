"""End-to-end: arq tasks against Postgres with Spotify + Deezer mocked."""

import io
import wave
from datetime import datetime, timedelta

import httpx
import numpy as np
import pytest
import respx
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.audio.preview import DEEZER_API
from app.audio.store import features_for_songs, save_features
from app.audio.tasks import analyze_pending, analyze_song, pending_songids
from app.core.config import get_settings
from app.models import AudioFeatures
from tests.audio.signals import click_track
from tests.factories import Factory

SPOTIFY = get_settings().spotify_api_url


def _wav(y: np.ndarray, sr: int = 22050) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((y * 32767).astype(np.int16).tobytes())
    return buf.getvalue()


@pytest.fixture
async def ctx():
    async with httpx.AsyncClient() as http:
        yield {"http": http}


async def test_analyze_song_via_isrc(ctx: dict, factory: Factory, session: AsyncSession) -> None:
    await factory.user()
    artist = await factory.artist("Daft Punk")
    song = await factory.song("One More Time", artist)
    track_id = song.uri.split(":")[-1]
    with respx.mock:
        respx.get(f"{SPOTIFY}/tracks/{track_id}").respond(
            json={"id": track_id, "preview_url": None, "external_ids": {"isrc": "GBDUW0000053"}}
        )
        respx.get(f"{DEEZER_API}/track/isrc:GBDUW0000053").respond(
            json={"preview": "https://cdnt-preview.dzcdn.net/a.mp3"}
        )
        respx.get("https://cdnt-preview.dzcdn.net/a.mp3").respond(content=_wav(click_track(120)))
        result = await analyze_song(ctx, song.songid)

    assert result["status"] == "ok"
    assert result["source"] == "deezer_isrc"
    assert result["tempo"] == pytest.approx(120, abs=2)
    feats = await features_for_songs(session, [song.songid, 999])
    assert set(feats) == {song.songid}
    assert feats[song.songid]["tempo"] == pytest.approx(120, abs=2)


async def test_expired_token_is_refreshed_and_saved(
    ctx: dict, factory: Factory, session: AsyncSession
) -> None:
    user = await factory.user()
    song = await factory.song("X")
    track_id = song.uri.split(":")[-1]
    with respx.mock:
        respx.get(f"{SPOTIFY}/tracks/{track_id}").mock(
            side_effect=[
                httpx.Response(401),
                httpx.Response(200, json={"id": track_id, "preview_url": None}),
            ]
        )
        respx.post(f"{get_settings().spotify_accounts_url}/api/token").respond(
            json={"access_token": "fresh"}
        )
        respx.get(f"{DEEZER_API}/search").respond(json={"data": []})
        result = await analyze_song(ctx, song.songid)
    assert result["status"] == "no_preview"
    await session.refresh(user)
    assert user.token == "fresh"


async def test_spotify_failure_tolerated_and_errors_recorded(
    ctx: dict, factory: Factory, session: AsyncSession
) -> None:
    await factory.user()
    song = await factory.song("Broken")
    with respx.mock:
        respx.get(url__startswith=f"{SPOTIFY}/tracks/").respond(403)
        respx.get(f"{DEEZER_API}/search").respond(
            json={
                "data": [
                    {"title": "Broken", "artist": {"name": "Artist"}, "preview": "https://x/b.mp3"}
                ]
            }
        )
        respx.get("https://x/b.mp3").respond(content=b"definitely not audio" * 100)
        result = await analyze_song(ctx, song.songid)
    assert result == {"songid": song.songid, "status": "error", "source": "deezer_search"}
    row = await session.get(AudioFeatures, song.songid)
    assert row is not None and row.status == "error" and row.energy is None


async def test_analyze_pending_orders_by_plays_and_retries(
    ctx: dict, factory: Factory, session: AsyncSession
) -> None:
    user = await factory.user()
    a, b, c = [await factory.song(n) for n in "abc"]
    now = datetime(2026, 6, 1)
    await factory.plays(user, b, [now + timedelta(minutes=i) for i in range(3)])
    await factory.plays(user, c, [now])
    assert await pending_songids(10) == [b.songid, c.songid, a.songid]

    # c already done, a failed long ago (retry due)
    await save_features(session, c.songid, status="ok", source="x", features={"energy": 0.5})
    await save_features(session, a.songid, status="error")
    await session.execute(
        update(AudioFeatures)
        .where(AudioFeatures.songid == a.songid)
        .values(analyzed_at=datetime(2020, 1, 1))
    )
    await session.commit()
    assert await pending_songids(10) == [b.songid, a.songid]

    with respx.mock:
        respx.get(url__startswith=f"{SPOTIFY}/tracks/").respond(
            json={"preview_url": "https://p.scdn.co/p.mp3"}
        )
        respx.get("https://p.scdn.co/p.mp3").respond(content=_wav(click_track(100)))
        summary = await analyze_pending(ctx, limit=10)
    assert summary == {"analyzed": 2, "ok": 2}
    assert await pending_songids(10) == []
    rows = (await session.scalars(select(AudioFeatures).order_by(AudioFeatures.songid))).all()
    assert [r.status for r in rows] == ["ok", "ok", "ok"]
    assert {r.source for r in rows if r.songid != c.songid} == {"spotify"}


async def test_analyze_pending_without_users_uses_deezer_only(ctx: dict, factory: Factory) -> None:
    song = await factory.song("Lonely")
    with respx.mock:
        respx.get(f"{DEEZER_API}/search").respond(json={"data": []})
        assert await analyze_pending(ctx) == {"analyzed": 1, "no_preview": 1}
    assert await analyze_pending(ctx) == {"analyzed": 0}
    assert song.songid
