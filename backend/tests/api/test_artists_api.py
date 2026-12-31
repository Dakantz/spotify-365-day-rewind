import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Artist
from tests.conftest import auth_headers
from tests.seed import World


async def test_artist_search(
    client: httpx.AsyncClient, world: World, session: AsyncSession
) -> None:
    session.add(Artist(name="Bonobo", uri=world.bonobo.uri))  # legacy duplicate row
    await session.commit()
    h = auth_headers(world.alice)
    r = await client.get("/api/artists/search", params={"q": "bo"}, headers=h)
    assert [(a["name"], a["id"]) for a in r.json()] == [
        ("Bonobo", world.bonobo.uri.split(":")[-1]),
        ("Caribou", world.caribou.uri.split(":")[-1]),
    ]
    assert r.json()[0]["genres"] == ["electronic"]
    r = await client.get("/api/artists/search", params={"q": "O", "limit": 2}, headers=h)
    assert [a["name"] for a in r.json()] == ["Aurora", "Bonobo"]
    assert (await client.get("/api/artists/search", params={"q": "%"}, headers=h)).json() == []
    assert (await client.get("/api/artists/search", params={"q": ""}, headers=h)).status_code == 422
