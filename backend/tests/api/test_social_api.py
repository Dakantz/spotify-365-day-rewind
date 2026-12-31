import httpx

from app.core.redis import get_redis
from app.spotify.catalog import Catalog
from tests.conftest import auth_headers
from tests.seed import World

PERIOD = {"from": "2026-03-01T00:00:00Z", "to": "2026-03-08T00:00:00Z"}


async def test_leaderboard(client: httpx.AsyncClient, world: World) -> None:
    await Catalog(await get_redis()).remember(world.alice.uri, {"image_url": "https://img/a.jpg"})
    r = await client.get("/api/leaderboard", params=PERIOD, headers=auth_headers(world.carol))
    assert [(e["rank"], e["user"]["name"], e["minutes"], e["is_me"]) for e in r.json()] == [
        (1, "Alice", 25.0, False),
        (2, "Bob", 17.0, False),
    ]
    assert r.json()[0]["user"] == {
        "id": world.alice.spotify_id,
        "name": "Alice",
        "image_url": "https://img/a.jpg",
    }
    mine = await client.get(
        "/api/leaderboard",
        params={**PERIOD, "artist_id": world.bonobo.uri.split(":")[-1], "limit": 1},
        headers=auth_headers(world.alice),
    )
    assert [(e["user"]["name"], e["is_me"]) for e in mine.json()] == [("Alice", True)]


async def test_user_search(client: httpx.AsyncClient, world: World) -> None:
    h = auth_headers(world.alice)
    r = await client.get("/api/users/search", params={"q": "o"}, headers=h)
    assert [u["name"] for u in r.json()] == ["Bob"]  # Carol is private
    assert (await client.get("/api/users/search", headers=h)).status_code == 422


async def test_profile_privacy(client: httpx.AsyncClient, world: World) -> None:
    carol = world.carol.spotify_id
    assert (
        await client.get(f"/api/users/{carol}", headers=auth_headers(world.alice))
    ).status_code == 404
    own = await client.get(f"/api/users/{carol}", params=PERIOD, headers=auth_headers(world.carol))
    assert own.status_code == 200 and own.json()["top_tracks"][0]["track"]["name"] == "Kerala"
    bob = await client.get(
        f"/api/users/{world.bob.spotify_id}", params=PERIOD, headers=auth_headers(world.alice)
    )
    assert [a["artist"]["name"] for a in bob.json()["top_artists"]] == ["Daft", "Bonobo"]
    assert (
        await client.get("/api/users/ghost", headers=auth_headers(world.alice))
    ).status_code == 404


async def test_compare(client: httpx.AsyncClient, world: World) -> None:
    h = auth_headers(world.alice)
    r = await client.get(f"/api/compare/{world.bob.spotify_id}", params=PERIOD, headers=h)
    body = r.json()
    assert body["match"] == 34 and body["other"]["name"] == "Bob"
    assert [s["artist"]["name"] for s in body["shared_artists"]] == ["Bonobo"]
    me = await client.get(f"/api/compare/{world.alice.spotify_id}", params=PERIOD, headers=h)
    assert me.json()["match"] == 100
    assert (
        await client.get(f"/api/compare/{world.carol.spotify_id}", headers=h)
    ).status_code == 404
