import json
from datetime import datetime, timedelta

import httpx
import pytest
import respx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audio.store import save_features
from app.jobs import names, tasks
from app.models import Playlist, Song, User
from app.schemas.playlist import PlaylistParams
from app.services.playlists import (
    TARGET_CHILL,
    TARGET_UPBEAT,
    PlaylistService,
    due_playlists,
    is_due,
    parse_params,
    pick_closest,
    utcnow,
)
from app.spotify.client import SpotifyClient, id_from_uri
from tests.factories import Factory
from tests.jobs.conftest import sp_track

DAY = timedelta(days=1)
WEEK_MS = 7 * 24 * 3600 * 1000

CHILL = {"acousticness": 0.9, "danceability": 0.3, "energy": 0.2, "instrumentalness": 0.8}
UPBEAT = {"acousticness": 0.3, "danceability": 0.9, "energy": 0.8, "instrumentalness": 0.2}
FULL = {"valence": 0.5, "tempo": 120.0}


def params(**kw: object) -> PlaylistParams:
    return PlaylistParams.model_validate({"name": "Mix", "timespan_ms": WEEK_MS, **kw})


async def ranked_songs(factory: Factory, user: User, n: int) -> list[Song]:
    """``n`` songs; song i has ``n - i`` plays within the last week (so rank == index)."""
    now = utcnow()
    songs = []
    for i in range(n):
        song = await factory.song(f"S{i:02d}")
        await factory.plays(user, song, [now - timedelta(minutes=10 * k + 1) for k in range(n - i)])
        songs.append(song)
    return songs


def service(session: AsyncSession, user: User, **kw: object) -> PlaylistService:
    return PlaylistService(session, user, SpotifyClient(user.token), **kw)  # type: ignore[arg-type]


def no_spotify_features(router: respx.MockRouter) -> respx.Route:
    return router.get("/audio-features").mock(return_value=httpx.Response(403))


# -- pure helpers ------------------------------------------------------------------------------
def test_pick_closest_keeps_rank_order_and_skips_unknown() -> None:
    from app.schemas.common import TrackRef

    refs = [
        TrackRef(
            id=f"t{i}",
            uri=f"u{i}",
            name="",
            artist_id="",
            artist_name="",
            album_id="",
            album_name="",
            duration_ms=1,
            explicit=False,
        )
        for i in range(6)
    ]
    feats = {"u0": UPBEAT, "u1": CHILL, "u3": CHILL, "u4": UPBEAT, "u5": CHILL}
    picked = pick_closest(refs, feats, TARGET_CHILL, size=2, min_known=1)
    assert [r.uri for r in picked or []] == ["u1", "u3"]
    assert pick_closest(refs, feats, TARGET_CHILL, min_known=10) is None
    assert pick_closest(refs, {}, TARGET_UPBEAT, min_known=1) is None


def test_is_due_per_interval() -> None:
    now = datetime(2026, 12, 31, 4, 20)
    daily, weekly = params(refreshEvery="DAILY"), params(refreshEvery="WEEKLY")
    monthly, never = params(refreshEvery="MONTHLY"), params(refreshEvery="NEVER")
    # yesterday's run finished a few minutes later than today's check: still due
    assert is_due(daily, now - DAY + timedelta(minutes=5), now)
    assert not is_due(daily, now - timedelta(hours=12), now)
    assert is_due(weekly, now - 7 * DAY, now)
    assert not is_due(weekly, now - 5 * DAY, now)
    assert is_due(monthly, now - 30 * DAY, now)
    assert not is_due(monthly, now - 20 * DAY, now)
    assert not is_due(never, now - 365 * DAY, now)


def test_parse_legacy_parameters() -> None:
    legacy = {
        "mode": "TOP",
        "filtering": "TOP_CHILL",
        "refreshEvery": "WEEKLY",
        "timespan_ms": 2592000000,
        "name": "Old one",
        "source": "PERSONAL",
        "description": None,
    }
    p = parse_params(legacy)
    assert p is not None and p.with_user == [] and p.refreshEvery == "WEEKLY"
    assert parse_params({"name": "broken"}) is None


# -- TOP ---------------------------------------------------------------------------------------
async def test_top_personal_and_global(session: AsyncSession, factory: Factory) -> None:
    me, other = await factory.user("Me"), await factory.user("Other")
    songs = await ranked_songs(factory, me, 35)
    hit = await factory.song("Other's hit")
    now = utcnow()
    await factory.plays(other, hit, [now - timedelta(seconds=s + 1) for s in range(100)])
    old = await factory.song("Too old")
    await factory.plays(me, old, [now - 30 * DAY - timedelta(minutes=m) for m in range(50)])

    personal = await service(session, me).songs_for(params())
    assert [t.uri for t in personal] == [s.uri for s in songs[:30]]
    assert personal[0].name == "S00" and personal[0].artist_name

    global_ = await service(session, me).songs_for(params(source="GLOBAL"))
    assert global_[0].uri == hit.uri
    assert len(global_) == 30


async def test_top_chill_uses_local_features(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    me = await factory.user()
    songs = await ranked_songs(factory, me, 40)
    # 12 known songs: the odd ones chill, the even ones upbeat; the rest are unknown
    for i, song in enumerate(songs[:12]):
        await save_features(
            session, song.songid, status="ok", features={**(CHILL if i % 2 else UPBEAT), **FULL}
        )
    await save_features(session, songs[20].songid, status="no_preview")
    await session.commit()
    sp = no_spotify_features(spotify_api)

    picked = await service(session, me).songs_for(params(filtering="TOP_CHILL"))

    # all 12 known songs fit into 30, closest first: but order stays by rank
    assert [t.uri for t in picked] == [s.uri for s in songs[:12]]
    assert sp.called  # unknown songs were looked up on Spotify (and that failed)

    picked = await PlaylistService(session, me, SpotifyClient(me.token))._top(
        params(filtering="TOP_CHILL"), utcnow() - 7 * DAY, utcnow(), me.userid
    )
    assert len(picked) == 12


async def test_top_upbeat_prefers_closest_when_more_than_30_known(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    me = await factory.user()
    songs = await ranked_songs(factory, me, 40)
    for i, song in enumerate(songs):
        await save_features(
            session, song.songid, status="ok", features={**(UPBEAT if i < 25 else CHILL), **FULL}
        )
    await session.commit()
    no_spotify_features(spotify_api)

    picked = await service(session, me).songs_for(params(filtering="TOP_UPBEAT"))
    assert len(picked) == 30
    assert [t.uri for t in picked[:25]] == [s.uri for s in songs[:25]]


async def test_top_filter_falls_back_to_spotify_features(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    me = await factory.user()
    songs = await ranked_songs(factory, me, 12)
    upbeat_ids = {id_from_uri(s.uri) for s in songs[::3]}

    def handler(request: httpx.Request) -> httpx.Response:
        ids = request.url.params["ids"].split(",")
        return httpx.Response(
            200,
            json={
                "audio_features": [{"id": i, **(UPBEAT if i in upbeat_ids else CHILL)} for i in ids]
            },
        )

    route = spotify_api.get("/audio-features").mock(side_effect=handler)
    picked = await service(session, me).songs_for(params(filtering="TOP_UPBEAT"))
    assert route.called
    assert len(picked) == 12  # all known; fewer than 30 so all are kept in rank order
    assert [t.uri for t in picked] == [s.uri for s in songs]


async def test_top_filter_without_any_features_is_plain_top(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    me = await factory.user()
    songs = await ranked_songs(factory, me, 35)
    for song in songs[:5]:  # too few known songs to filter meaningfully
        await save_features(session, song.songid, status="ok", features={**CHILL, **FULL})
    await session.commit()
    no_spotify_features(spotify_api)

    picked = await service(session, me).songs_for(params(filtering="TOP_CHILL"))
    assert [t.uri for t in picked] == [s.uri for s in songs[:30]]


# -- REDISCOVER / RECOMMENDATIONS ----------------------------------------------------------
async def seed_rediscover(factory: Factory, me: User) -> dict[str, Song]:
    now = utcnow()
    forgotten = await factory.song("Forgotten")  # 5 old plays, none recent
    still_hot = await factory.song("Still hot")  # old + recent plays
    once = await factory.song("Once")  # just one old play
    second = await factory.song("Second")  # 3 old plays
    await factory.plays(me, forgotten, [now - 60 * DAY - timedelta(hours=h) for h in range(5)])
    await factory.plays(me, still_hot, [now - 60 * DAY - timedelta(hours=h) for h in range(9)])
    await factory.plays(me, still_hot, [now - DAY])
    await factory.plays(me, once, [now - 90 * DAY])
    await factory.plays(me, second, [now - 40 * DAY - timedelta(hours=h) for h in range(3)])
    return {"forgotten": forgotten, "hot": still_hot, "once": once, "second": second}


async def test_rediscover(session: AsyncSession, factory: Factory) -> None:
    me, other = await factory.user("Me"), await factory.user("Other")
    s = await seed_rediscover(factory, me)
    # another user's recent play does not count against "my" forgotten song...
    await factory.plays(other, s["forgotten"], [utcnow() - DAY])

    picked = await service(session, me).songs_for(params(mode="REDISCOVER"))
    assert [t.name for t in picked] == ["Forgotten", "Second"]

    # ...but globally it was played recently
    picked = await service(session, me).songs_for(params(mode="REDISCOVER", source="GLOBAL"))
    assert [t.name for t in picked] == ["Second"]


async def test_recommendations(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    me = await factory.user()
    songs = await ranked_songs(factory, me, 4)
    route = spotify_api.get("/recommendations").mock(
        return_value=httpx.Response(200, json={"tracks": [sp_track(70), sp_track(71)]})
    )
    picked = await service(session, me).songs_for(params(mode="RECOMMENDATIONS"))

    assert [t.uri for t in picked] == ["spotify:track:track70", "spotify:track:track71"]
    assert picked[0].image_url == "https://img/album70-640.jpg"
    q = route.calls.last.request.url.params
    assert q["seed_tracks"].split(",") == [id_from_uri(s.uri) for s in songs[:2]]
    assert len(q["seed_artists"].split(",")) == 3


async def test_recommendations_unavailable_falls_back_to_rediscover(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    me = await factory.user()
    await seed_rediscover(factory, me)
    spotify_api.get("/recommendations").mock(return_value=httpx.Response(404))
    picked = await service(session, me).songs_for(params(mode="RECOMMENDATIONS"))
    assert [t.name for t in picked] == ["Forgotten", "Second"]


async def test_recommendations_without_history(session: AsyncSession, factory: Factory) -> None:
    me = await factory.user()
    assert await service(session, me).songs_for(params(mode="RECOMMENDATIONS")) == []


# -- COLLABORATIVE -------------------------------------------------------------------------
async def test_collaborative_blends_public_users(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    me = await factory.user("Me")
    friend = await factory.user("Friend", public=True)
    private = await factory.user("Private", public=False)
    shared = await factory.song("Shared")
    mine = await factory.song("Mine")
    now = utcnow()
    await factory.plays(me, shared, [now - timedelta(hours=1), now - timedelta(hours=2)])
    await factory.plays(me, mine, [now - timedelta(hours=3)])
    await factory.plays(friend, shared, [now - timedelta(hours=1)])
    liked = {
        me.token: [sp_track(1)],
        friend.token: [sp_track(1), sp_track(2)],
        private.token: [sp_track(3)],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        token = request.headers["Authorization"].removeprefix("Bearer ")
        items = [{"track": t} for t in liked[token]] if request.url.params["offset"] == "0" else []
        return httpx.Response(200, json={"items": items, "next": None})

    route = spotify_api.get("/me/tracks").mock(side_effect=handler)
    friend_id, private_id = friend.spotify_id, private.spotify_id

    picked = await service(session, me).songs_for(
        params(mode="COLLABORATIVE", with_user=[friend_id, private_id])
    )

    used_tokens = {c.request.headers["Authorization"] for c in route.calls}
    assert used_tokens == {f"Bearer {me.token}", f"Bearer {friend.token}"}
    uris = [t.uri for t in picked]
    # liked by both users / played by both users share the top (0.5*300 + 0.5*300 each)
    assert set(uris[:2]) == {"spotify:track:track1", shared.uri}
    assert set(uris) == {"spotify:track:track1", "spotify:track:track2", shared.uri, mine.uri}
    assert "spotify:track:track3" not in uris


# -- create / refresh / deactivate ---------------------------------------------------------
def mock_playlist_endpoints(router: respx.MockRouter, pid: str = "pl1") -> dict[str, respx.Route]:
    return {
        "create": router.post("/me/playlists").mock(
            return_value=httpx.Response(201, json={"id": pid, "uri": f"spotify:playlist:{pid}"})
        ),
        "replace": router.put(f"/playlists/{pid}/items").mock(
            return_value=httpx.Response(200, json={"snapshot_id": "x"})
        ),
        "add": router.post(f"/playlists/{pid}/items").mock(
            return_value=httpx.Response(201, json={"snapshot_id": "y"})
        ),
        "details": router.put(f"/playlists/{pid}").mock(return_value=httpx.Response(200)),
    }


async def test_create_playlist(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    me = await factory.user()
    songs = await ranked_songs(factory, me, 3)
    routes = mock_playlist_endpoints(spotify_api)
    p = params(name="Weekly hits", refreshEvery="DAILY", description="My stuff")

    row = await service(session, me).create(p)

    body = json.loads(routes["create"].calls.last.request.content)
    assert body["name"] == "Weekly hits" and body["public"] is True
    uris = json.loads(routes["replace"].calls.last.request.content)["uris"]
    assert uris == [s.uri for s in songs]
    desc = json.loads(routes["details"].calls.last.request.content)["description"]
    assert desc.startswith("My stuff · Created by 365 days of rewind. Last update: ")
    assert utcnow().strftime("%Y-%m-%d") in desc

    stored = (await session.execute(select(Playlist))).scalar_one()
    assert stored.playlistid == row.playlistid
    assert stored.uri == "spotify:playlist:pl1" and stored.active
    assert stored.userid == me.userid
    assert stored.parameters["refreshEvery"] == "DAILY"
    assert stored.parameters == p.model_dump(mode="json")


async def test_preview_does_not_touch_spotify_playlists(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    me = await factory.user()
    await ranked_songs(factory, me, 2)
    routes = mock_playlist_endpoints(spotify_api)
    assert len(await service(session, me).preview(params())) == 2
    assert not routes["create"].called
    assert (await session.execute(select(Playlist))).first() is None


async def make_row(session: AsyncSession, user: User, **kw: object) -> Playlist:
    row = Playlist(
        userid=user.userid,
        parameters=params(**kw).model_dump(mode="json"),
        uri="spotify:playlist:pl1",
        active=True,
        last_update=utcnow() - 8 * DAY,
    )
    session.add(row)
    await session.commit()
    return row


async def test_refresh_updates_existing_playlist(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    me = await factory.user()
    await ranked_songs(factory, me, 2)
    row = await make_row(session, me)
    before = row.last_update
    routes = mock_playlist_endpoints(spotify_api)
    spotify_api.get("/me/playlists").mock(
        return_value=httpx.Response(
            200, json={"items": [None, {"uri": "spotify:playlist:pl1"}], "next": None}
        )
    )
    assert await service(session, me).refresh(row) is True
    assert routes["replace"].called
    await session.refresh(row)
    assert row.active and row.last_update > before


async def test_refresh_deactivates_missing_playlist(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    me = await factory.user()
    row = await make_row(session, me)
    routes = mock_playlist_endpoints(spotify_api)
    spotify_api.get("/me/playlists").mock(
        return_value=httpx.Response(200, json={"items": [{"uri": "spotify:playlist:zz"}]})
    )
    assert await service(session, me).refresh(row) is False
    assert not routes["replace"].called
    await session.refresh(row)
    assert row.active is False  # kept (not hard-deleted), just deactivated


async def test_refresh_inactive_is_noop(session: AsyncSession, factory: Factory) -> None:
    me = await factory.user()
    row = await make_row(session, me)
    await service(session, me).deactivate(row)
    assert await service(session, me).refresh(row) is False


async def test_refresh_playlist_task(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter, ctx: dict
) -> None:
    me = await factory.user()
    await ranked_songs(factory, me, 1)
    row = await make_row(session, me)
    routes = mock_playlist_endpoints(spotify_api)
    spotify_api.get("/me/playlists").mock(
        return_value=httpx.Response(200, json={"items": [{"uri": row.uri}]})
    )
    # artwork lookups for the catalog cache (best effort)
    spotify_api.get(url__regex=r".*/(tracks|albums)/.*").mock(return_value=httpx.Response(404))
    assert await tasks.refresh_playlist(ctx, row.playlistid) is True
    assert routes["replace"].called
    assert await tasks.refresh_playlist(ctx, 999) is False


# -- cron selection ----------------------------------------------------------------------------
async def test_due_playlists_and_cron_enqueue(
    session: AsyncSession, factory: Factory, ctx: dict
) -> None:
    me = await factory.user()
    now = utcnow()

    async def row(every: str, age: timedelta, active: bool = True) -> int:
        r = Playlist(
            userid=me.userid,
            parameters=params(refreshEvery=every).model_dump(mode="json"),
            uri=f"spotify:playlist:{every}{age.days}",
            active=active,
            last_update=now - age,
        )
        session.add(r)
        await session.commit()
        return r.playlistid

    daily_due = await row("DAILY", DAY)
    await row("DAILY", timedelta(hours=3))
    weekly_due = await row("WEEKLY", 8 * DAY)
    await row("WEEKLY", 2 * DAY)
    await row("MONTHLY", 10 * DAY)
    await row("NEVER", 400 * DAY)
    await row("DAILY", 5 * DAY, active=False)

    assert sorted(p.playlistid for p in await due_playlists(session)) == [daily_due, weekly_due]

    assert await tasks.refresh_due_playlists(ctx) == 2
    jobs = await ctx["redis"].queued_jobs()
    assert sorted((j.function, j.args) for j in jobs) == [
        (names.REFRESH_PLAYLIST, (daily_due,)),
        (names.REFRESH_PLAYLIST, (weekly_due,)),
    ]
    # running the cron again does not queue duplicates while the jobs are pending
    await tasks.refresh_due_playlists(ctx)
    assert len(await ctx["redis"].queued_jobs()) == 2


@pytest.mark.parametrize("mode", ["TOP", "COLLABORATIVE", "RECOMMENDATIONS", "REDISCOVER"])
async def test_every_mode_handles_empty_history(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter, mode: str
) -> None:
    me = await factory.user()
    spotify_api.get("/me/tracks").mock(return_value=httpx.Response(200, json={"items": []}))
    assert await service(session, me).songs_for(params(mode=mode)) == []
