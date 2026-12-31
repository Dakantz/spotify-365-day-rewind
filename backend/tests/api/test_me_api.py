import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import get_redis
from app.models import User
from tests.api.conftest import FakeSpotify, queued
from tests.conftest import auth_headers
from tests.seed import World

NOW_PLAYING = "https://api.spotify.com/v1/me/player/currently-playing"
TRACK = {
    "type": "track",
    "id": "t1",
    "uri": "spotify:track:t1",
    "name": "Live Song",
    "duration_ms": 200_000,
    "explicit": True,
    "artists": [{"id": "a1", "name": "Live Artist", "uri": "spotify:artist:a1"}],
    "album": {
        "id": "al1",
        "uri": "spotify:album:al1",
        "name": "Live Album",
        "images": [
            {"url": "https://img/big.jpg", "width": 1000},
            {"url": "https://img/640.jpg", "width": 640},
        ],
    },
}


async def test_get_me(client: httpx.AsyncClient, world: World) -> None:
    r = await client.get("/api/me", headers=auth_headers(world.alice))
    assert r.status_code == 200
    me = r.json()
    assert (me["id"], me["name"], me["total_plays"]) == (world.alice.spotify_id, "Alice", 9)
    assert me["first_play"] == "2025-06-01T12:00:00"
    assert me["allow_public_display"] is True and me["image_url"] is None


async def test_patch_me(client: httpx.AsyncClient, world: World, session: AsyncSession) -> None:
    r = await client.patch(
        "/api/me",
        headers=auth_headers(world.alice),
        json={"allow_public_display": False, "report_weekly": True},
    )
    assert r.status_code == 200
    assert (r.json()["allow_public_display"], r.json()["report_weekly"]) == (False, True)
    assert r.json()["report_monthly"] is False
    uid = world.alice.userid
    session.expire_all()
    u = await session.get(User, uid)
    assert u is not None and (u.allow_public_display, u.report_weekly) == (False, True)
    bad = await client.patch("/api/me", headers=auth_headers(u), json={"report_weekly": "x"})
    assert bad.status_code == 422


async def test_export_and_delete_queue_jobs(client: httpx.AsyncClient, world: World) -> None:
    h = auth_headers(world.alice)
    r = await client.post("/api/me/export", headers=h)
    assert r.status_code == 202 and r.json()["message"]
    assert await queued("export_user") == [(world.alice.userid,)]
    r = await client.delete("/api/me", headers=h)
    assert r.status_code == 202
    assert await queued("delete_user") == [(world.alice.userid,)]
    assert (await client.delete("/api/me")).status_code == 401


async def test_now_playing(client: httpx.AsyncClient, world: World, spotify: FakeSpotify) -> None:
    h = auth_headers(world.alice)
    spotify.on("GET", NOW_PLAYING, httpx.Response(204))
    assert (await client.get("/api/me/now-playing", headers=h)).json() == {
        "is_playing": False,
        "track": None,
        "progress_ms": None,
    }
    spotify.on("GET", NOW_PLAYING, json={"is_playing": True, "progress_ms": 1234, "item": TRACK})
    body = (await client.get("/api/me/now-playing", headers=h)).json()
    assert body["is_playing"] is True and body["progress_ms"] == 1234
    assert body["track"] == {
        "id": "t1",
        "uri": "spotify:track:t1",
        "name": "Live Song",
        "artist_id": "a1",
        "artist_name": "Live Artist",
        "album_id": "al1",
        "album_name": "Live Album",
        "image_url": "https://img/640.jpg",
        "duration_ms": 200_000,
        "explicit": True,
    }
    assert (
        await (await get_redis()).exists("catalog:spotify:track:t1", "catalog:spotify:album:al1")
        == 2
    )
    # podcasts / ads have no track
    spotify.on(
        "GET",
        NOW_PLAYING,
        json={"is_playing": True, "item": {"type": "episode", "uri": "spotify:episode:e"}},
    )
    assert (await client.get("/api/me/now-playing", headers=h)).json()["is_playing"] is False
    spotify.on("GET", NOW_PLAYING, json={"error": "forbidden"}, status=403)
    assert (await client.get("/api/me/now-playing", headers=h)).json()["is_playing"] is False
