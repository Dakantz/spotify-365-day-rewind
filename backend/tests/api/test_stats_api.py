import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import get_redis
from app.models import Album
from app.services.timeutil import today
from tests.api.conftest import FakeSpotify
from tests.conftest import auth_headers
from tests.seed import World

PERIOD = {"from": "2026-03-01T00:00:00Z", "to": "2026-03-08T00:00:00Z"}

PROTECTED = [
    "/api/stats/summary",
    "/api/stats/timeline",
    "/api/stats/top/tracks",
    "/api/stats/top/artists",
    "/api/stats/top/albums",
    "/api/stats/top/genres",
    "/api/stats/recent",
    "/api/stats/rhythm",
    "/api/stats/calendar",
    "/api/stats/streaks",
    "/api/stats/discoveries",
    "/api/stats/repeats",
    "/api/stats/artists/abc",
    "/api/rewind",
    "/api/rewind/years",
    "/api/leaderboard",
    "/api/users/search?q=a",
    "/api/users/abc",
    "/api/compare/abc",
    "/api/artists/search?q=a",
    "/api/me",
    "/api/me/now-playing",
]


@pytest.mark.parametrize("path", PROTECTED)
async def test_requires_login(client: httpx.AsyncClient, path: str) -> None:
    assert (await client.get(path)).status_code == 401


async def test_summary(client: httpx.AsyncClient, world: World) -> None:
    h = auth_headers(world.alice)
    s = (await client.get("/api/stats/summary", params=PERIOD, headers=h)).json()
    assert (s["plays"], s["minutes"], s["active_days"], s["new_artists"]) == (7, 25.0, 4, 1)
    assert s["previous"] == {"plays": 1, "minutes": 5.0}
    assert s["start"] == "2026-03-01T00:00:00" and s["end"] == "2026-03-08T00:00:00"
    g = await client.get("/api/stats/summary", params={**PERIOD, "scope": "global"}, headers=h)
    assert g.json()["plays"] == 13
    # offsets are converted to UTC
    shifted = {"from": "2026-03-01T01:00:00+01:00", "to": "2026-03-08T01:00:00+01:00"}
    assert (await client.get("/api/stats/summary", params=shifted, headers=h)).json()["plays"] == 7


async def test_default_period_is_last_28_days(client: httpx.AsyncClient, world: World) -> None:
    s = (await client.get("/api/stats/summary", headers=auth_headers(world.alice))).json()
    assert s["plays"] == 0  # seed data is in March 2026


@pytest.mark.parametrize(
    "params",
    [
        {"scope": "everyone"},
        {"tz": "Mars/Olympus"},
        {"from": "2026-03-08T00:00:00Z", "to": "2026-03-01T00:00:00Z"},
        {"from": "yesterday"},
    ],
)
async def test_summary_validation(client: httpx.AsyncClient, world: World, params: dict) -> None:
    r = await client.get("/api/stats/summary", params=params, headers=auth_headers(world.alice))
    assert r.status_code == 422


async def test_timeline(client: httpx.AsyncClient, world: World) -> None:
    h = auth_headers(world.alice)
    t = (await client.get("/api/stats/timeline", params=PERIOD, headers=h)).json()
    assert t["scale"] == "day"
    assert [p["plays"] for p in t["points"]] == [2, 2, 1, 0, 2, 0, 0]
    assert t["points"][0] == {"start": "2026-03-01T00:00:00", "plays": 2, "minutes": 6.0}
    tokyo = await client.get(
        "/api/stats/timeline", params={**PERIOD, "tz": "Asia/Tokyo", "scale": "week"}, headers=h
    )
    assert [p["start"] for p in tokyo.json()["points"]] == [
        "2026-02-23T00:00:00",
        "2026-03-02T00:00:00",
    ]
    bad = await client.get("/api/stats/timeline", params={"scale": "year"}, headers=h)
    assert bad.status_code == 422
    huge = {"from": "2020-01-01T00:00:00Z", "to": "2026-01-01T00:00:00Z", "scale": "hour"}
    assert (await client.get("/api/stats/timeline", params=huge, headers=h)).status_code == 422
    huge["scale"] = "day"
    assert (await client.get("/api/stats/timeline", params=huge, headers=h)).status_code == 200


@pytest.mark.parametrize("kind", ["tracks", "artists", "albums", "genres"])
async def test_top_lists(client: httpx.AsyncClient, world: World, kind: str) -> None:
    h = auth_headers(world.alice)
    r = await client.get(f"/api/stats/top/{kind}", params={**PERIOD, "limit": 2}, headers=h)
    assert r.status_code == 200
    rows = r.json()
    assert [x["rank"] for x in rows] == [1, 2]
    expected_first = {
        "tracks": ("track", "Kerala"),
        "artists": ("artist", "Aurora"),
        "albums": ("album", "Kerala (album)"),
        "genres": ("genre", "indie"),
    }[kind]
    first = rows[0][expected_first[0]]
    assert (first if kind == "genres" else first["name"]) == expected_first[1]
    page = await client.get(
        f"/api/stats/top/{kind}", params={**PERIOD, "limit": 1, "offset": 1}, headers=h
    )
    assert [x["rank"] for x in page.json()] == [2]
    for params in ({"limit": 0}, {"limit": 51}, {"offset": -1}):
        assert (
            await client.get(f"/api/stats/top/{kind}", params=params, headers=h)
        ).status_code == 422


async def test_top_global_scope(client: httpx.AsyncClient, world: World) -> None:
    r = await client.get(
        "/api/stats/top/artists",
        params={**PERIOD, "scope": "global"},
        headers=auth_headers(world.bob),
    )
    assert [(a["artist"]["name"], a["minutes"]) for a in r.json()][:2] == [
        ("Bonobo", 30.0),
        ("Aurora", 13.0),
    ]


async def test_artwork_fetched_and_cached(
    client: httpx.AsyncClient, world: World, spotify: FakeSpotify, session: AsyncSession
) -> None:
    album = (
        await session.execute(select(Album).where(Album.albumid == world.s3.albumid))
    ).scalar_one()
    album_id = album.uri.split(":")[-1]
    spotify.on(
        "GET",
        f"https://api.spotify.com/v1/albums/{album_id}",
        json={"uri": album.uri, "images": [{"url": "https://img/k.jpg", "width": 300}]},
    )
    h = auth_headers(world.alice)
    params = {**PERIOD, "limit": 1}
    r = await client.get("/api/stats/top/tracks", params=params, headers=h)
    assert r.json()[0]["track"]["image_url"] == "https://img/k.jpg"
    calls = len(spotify.calls)
    again = await client.get("/api/stats/top/tracks", params=params, headers=h)
    assert again.json()[0]["track"]["image_url"] == "https://img/k.jpg"
    assert len(spotify.calls) == calls  # served from the redis catalog
    assert await (await get_redis()).exists(f"catalog:{album.uri}")


async def test_artwork_degrades_when_spotify_is_down(
    client: httpx.AsyncClient, world: World, spotify: FakeSpotify
) -> None:
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("spotify is down", request=request)

    for path in [f"/v1/artists/{world.aurora.uri.split(':')[-1]}"]:
        spotify.on("GET", f"https://api.spotify.com{path}", boom)
    r = await client.get("/api/stats/top/artists", params=PERIOD, headers=auth_headers(world.alice))
    assert r.status_code == 200
    assert [a["artist"]["image_url"] for a in r.json()] == [None, None, None]


async def test_recent(client: httpx.AsyncClient, world: World) -> None:
    h = auth_headers(world.alice)
    r = (await client.get("/api/stats/recent", params={"limit": 2}, headers=h)).json()
    assert [p["played_at"] for p in r] == ["2026-03-05T23:00:00", "2026-03-05T10:00:00"]
    older = await client.get(
        "/api/stats/recent", params={"limit": 50, "before": r[-1]["played_at"]}, headers=h
    )
    assert len(older.json()) == 7
    assert (
        await client.get("/api/stats/recent", params={"limit": 51}, headers=h)
    ).status_code == 422


async def test_rhythm(client: httpx.AsyncClient, world: World) -> None:
    h = auth_headers(world.alice)
    r = (await client.get("/api/stats/rhythm", params=PERIOD, headers=h)).json()
    assert (r["peak_hour"], r["persona"], r["tz"]) == (23, "night_owl", "UTC")
    t = (
        await client.get("/api/stats/rhythm", params={**PERIOD, "tz": "Asia/Tokyo"}, headers=h)
    ).json()
    assert (t["peak_hour"], t["persona"], t["tz"]) == (8, "early_bird", "Asia/Tokyo")


async def test_calendar_and_streaks(client: httpx.AsyncClient, world: World) -> None:
    h = auth_headers(world.alice)
    c = (await client.get("/api/stats/calendar", params={"year": 2026}, headers=h)).json()
    assert c["year"] == 2026 and len(c["days"]) == 5 and c["total_minutes"] == 30.0
    assert c["days"][0] == {"date": "2026-02-25", "plays": 1, "minutes": 5.0}
    default = (await client.get("/api/stats/calendar", headers=h)).json()
    assert default["year"] == today("UTC").year
    assert (
        await client.get("/api/stats/calendar", params={"year": 1}, headers=h)
    ).status_code == 422

    s = (await client.get("/api/stats/streaks", headers=h)).json()
    assert s["current"] is None  # last play was in March 2026
    assert s["longest"] == {"start": "2026-03-01", "end": "2026-03-03", "length": 3}


async def test_discoveries_and_repeats(client: httpx.AsyncClient, world: World) -> None:
    h = auth_headers(world.alice)
    d = (await client.get("/api/stats/discoveries", params=PERIOD, headers=h)).json()
    assert d["count"] == 1 and d["artists"][0]["artist"]["name"] == "Aurora"
    assert d["artists"][0]["first_played"] == "2026-03-01T08:00:00"
    r = (await client.get("/api/stats/repeats", params=PERIOD, headers=h)).json()
    assert [(x["track"]["name"], x["date"], x["plays"]) for x in r] == [
        ("Runaway", "2026-03-01", 2)
    ]


async def test_artist_detail(client: httpx.AsyncClient, world: World) -> None:
    h = auth_headers(world.alice)
    aid = world.bonobo.uri.split(":")[-1]
    d = (await client.get(f"/api/stats/artists/{aid}", params=PERIOD, headers=h)).json()
    assert (d["artist"]["name"], d["plays"], d["rank"], d["listener_rank"], d["listeners"]) == (
        "Bonobo",
        2,
        2,
        1,
        2,
    )
    assert d["artist"]["genres"] == ["electronic"]
    assert (await client.get("/api/stats/artists/nope", headers=h)).status_code == 404
