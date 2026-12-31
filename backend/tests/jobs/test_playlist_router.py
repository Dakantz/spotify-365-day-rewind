from datetime import timedelta

import httpx
import respx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import get_redis
from app.jobs import names
from app.models import Playlist, User
from app.services.playlists import utcnow
from tests.conftest import auth_headers
from tests.factories import Factory

WEEK_MS = 7 * 24 * 3600 * 1000
BODY = {"name": "Hits", "timespan_ms": WEEK_MS, "refreshEvery": "WEEKLY"}


async def add_playlist(session: AsyncSession, user: User, active: bool = True) -> Playlist:
    row = Playlist(
        userid=user.userid,
        parameters={**BODY, "mode": "TOP", "filtering": "TOP", "source": "PERSONAL"},
        uri=f"spotify:playlist:p{user.userid}",
        active=active,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


def mock_artwork(router: respx.MockRouter) -> None:
    router.get(url__regex=r".*/(tracks|albums)/.*").mock(return_value=httpx.Response(404))


async def test_requires_login(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/playlists")).status_code == 401
    assert (await client.post("/api/playlists/preview", json=BODY)).status_code == 401
    assert (await client.post("/api/playlists", json=BODY)).status_code == 401
    assert (await client.post("/api/playlists/1/refresh")).status_code == 401
    assert (await client.delete("/api/playlists/1")).status_code == 401


async def test_list_only_own_playlists(
    client: httpx.AsyncClient, session: AsyncSession, factory: Factory
) -> None:
    me, other = await factory.user("Me"), await factory.user("Other")
    mine = await add_playlist(session, me)
    await add_playlist(session, other)
    # rows with unparseable legacy parameters are skipped rather than failing the list
    session.add(Playlist(userid=me.userid, parameters={"bogus": 1}, uri="spotify:playlist:bad"))
    await session.commit()

    resp = await client.get("/api/playlists", headers=auth_headers(me))
    assert resp.status_code == 200
    data = resp.json()
    assert [p["id"] for p in data] == [mine.playlistid]
    assert data[0]["url"] == f"https://open.spotify.com/playlist/p{me.userid}"
    assert data[0]["params"]["refreshEvery"] == "WEEKLY"
    assert data[0]["active"] is True


async def test_preview(
    client: httpx.AsyncClient, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    me = await factory.user()
    song = await factory.song("Banger")
    await factory.plays(me, song, [utcnow() - timedelta(hours=1)])
    mock_artwork(spotify_api)

    resp = await client.post("/api/playlists/preview", json=BODY, headers=auth_headers(me))
    assert resp.status_code == 200
    assert [t["name"] for t in resp.json()] == ["Banger"]


async def test_preview_validates_body(client: httpx.AsyncClient, factory: Factory) -> None:
    me = await factory.user()
    bad = {**BODY, "mode": "NOPE"}
    resp = await client.post("/api/playlists/preview", json=bad, headers=auth_headers(me))
    assert resp.status_code == 422
    resp = await client.post(
        "/api/playlists/preview", json={"name": "x", "timespan_ms": 0}, headers=auth_headers(me)
    )
    assert resp.status_code == 422


async def test_create(
    client: httpx.AsyncClient, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    me = await factory.user()
    song = await factory.song("Banger")
    await factory.plays(me, song, [utcnow() - timedelta(hours=1)])
    mock_artwork(spotify_api)
    spotify_api.post("/me/playlists").mock(
        return_value=httpx.Response(201, json={"uri": "spotify:playlist:new1"})
    )
    items = spotify_api.put("/playlists/new1/items").mock(return_value=httpx.Response(200))
    spotify_api.put("/playlists/new1").mock(return_value=httpx.Response(200))

    resp = await client.post("/api/playlists", json=BODY, headers=auth_headers(me))
    assert resp.status_code == 200, resp.text
    out = resp.json()
    assert out["uri"] == "spotify:playlist:new1"
    assert out["params"]["name"] == "Hits" and out["active"] is True
    assert items.called

    listed = (await client.get("/api/playlists", headers=auth_headers(me))).json()
    assert [p["id"] for p in listed] == [out["id"]]


async def test_refresh_enqueues_job_for_owner_only(
    client: httpx.AsyncClient, session: AsyncSession, factory: Factory
) -> None:
    me, other = await factory.user("Me"), await factory.user("Other")
    row = await add_playlist(session, me)

    resp = await client.post(
        f"/api/playlists/{row.playlistid}/refresh", headers=auth_headers(other)
    )
    assert resp.status_code == 404
    resp = await client.post("/api/playlists/9999/refresh", headers=auth_headers(me))
    assert resp.status_code == 404

    resp = await client.post(f"/api/playlists/{row.playlistid}/refresh", headers=auth_headers(me))
    assert resp.status_code == 200
    jobs = await (await get_redis()).queued_jobs()
    assert [(j.function, j.args) for j in jobs] == [(names.REFRESH_PLAYLIST, (row.playlistid,))]


async def test_refresh_inactive_conflicts(
    client: httpx.AsyncClient, session: AsyncSession, factory: Factory
) -> None:
    me = await factory.user()
    row = await add_playlist(session, me, active=False)
    resp = await client.post(f"/api/playlists/{row.playlistid}/refresh", headers=auth_headers(me))
    assert resp.status_code == 409


async def test_delete_deactivates_for_owner_only(
    client: httpx.AsyncClient, session: AsyncSession, factory: Factory
) -> None:
    me, other = await factory.user("Me"), await factory.user("Other")
    row = await add_playlist(session, me)

    resp = await client.delete(f"/api/playlists/{row.playlistid}", headers=auth_headers(other))
    assert resp.status_code == 404

    resp = await client.delete(f"/api/playlists/{row.playlistid}", headers=auth_headers(me))
    assert resp.status_code == 200
    await session.refresh(row)
    assert row.active is False  # row kept, auto-refresh stopped
