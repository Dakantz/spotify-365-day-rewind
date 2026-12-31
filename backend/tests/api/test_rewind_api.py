import httpx

from tests.conftest import auth_headers
from tests.seed import World


async def test_years(client: httpx.AsyncClient, world: World) -> None:
    r = await client.get("/api/rewind/years", headers=auth_headers(world.alice))
    assert r.json() == {"years": [2026, 2025]}
    # 2025-06-01 12:00 UTC is still 2025 everywhere
    tz = await client.get(
        "/api/rewind/years", params={"tz": "Pacific/Kiritimati"}, headers=auth_headers(world.alice)
    )
    assert tz.json() == {"years": [2026, 2025]}


async def test_rewind_year(client: httpx.AsyncClient, world: World) -> None:
    r = await client.get("/api/rewind", params={"year": 2026}, headers=auth_headers(world.alice))
    assert r.status_code == 200
    body = r.json()
    assert body["title"] == "Your 2026 rewind"
    assert (body["start"], body["end"]) == ("2026-01-01T00:00:00", "2027-01-01T00:00:00")
    kinds = [s["kind"] for s in body["slides"]]
    assert kinds[0] == "intro" and kinds[-1] == "outro" and "on_repeat" in kinds
    assert body["slides"][1]["kind"] == "minutes" and body["slides"][1]["minutes"] == 30.0


async def test_rewind_range_and_empty(client: httpx.AsyncClient, world: World) -> None:
    h = auth_headers(world.bob)
    r = await client.get(
        "/api/rewind",
        params={"from": "2026-03-01T00:00:00Z", "to": "2026-03-08T00:00:00Z"},
        headers=h,
    )
    assert r.json()["title"] == "Your rewind"
    assert "on_repeat" not in [s["kind"] for s in r.json()["slides"]]
    empty = await client.get("/api/rewind", params={"year": 2024}, headers=h)
    assert [s["kind"] for s in empty.json()["slides"]] == ["intro", "outro"]
    assert (await client.get("/api/rewind", params={"year": 1999}, headers=h)).status_code == 422
    bad = {"from": "2026-03-08T00:00:00Z", "to": "2026-03-01T00:00:00Z"}
    assert (await client.get("/api/rewind", params=bad, headers=h)).status_code == 422
