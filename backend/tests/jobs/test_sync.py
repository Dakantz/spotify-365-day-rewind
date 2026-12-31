import asyncio
import json
from datetime import datetime

import httpx
import respx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_sessionmaker
from app.core.redis import get_redis
from app.jobs import names, tasks
from app.models import Album, Artist, ArtistGenre, Genre, Play, Song
from app.services.sync import SyncService, parse_played_at, to_ms
from app.spotify.catalog import Catalog
from app.spotify.client import SpotifyClient
from tests.factories import Factory
from tests.jobs.conftest import (
    ACCOUNTS,
    artist_full,
    play_item,
    recently_played_page,
    sp_track,
    token_response,
)

GENRES = {1: ["indie", "pop"], 2: ["indie", "rock"], 3: []}


def mock_artists(router: respx.MockRouter, genres: dict[int, list[str]] = GENRES) -> respx.Route:
    def handler(request: httpx.Request, aid: str) -> httpx.Response:
        n = int(aid.removeprefix("artist"))
        return httpx.Response(200, json=artist_full(n, genres.get(n, [])))

    return router.get(url__regex=r".*/artists/(?P<aid>\w+)$").mock(side_effect=handler)


def mock_recent(router: respx.MockRouter, items: list[dict]) -> respx.Route:
    return router.get("/me/player/recently-played").mock(
        return_value=httpx.Response(200, json=recently_played_page(items))
    )


async def count(session: AsyncSession, model: type) -> int:
    return (await session.execute(select(func.count()).select_from(model))).scalar_one()


def test_parse_played_at_truncates_to_ms_naive_utc() -> None:
    dt = parse_played_at("2026-12-30T10:00:00.123456Z")
    assert dt == datetime(2026, 12, 30, 10, 0, 0, 123000)
    assert dt.tzinfo is None
    assert parse_played_at("2026-12-30T11:00:00+01:00") == datetime(2026, 12, 30, 10)
    assert to_ms(datetime(1970, 1, 1, 0, 0, 1, 500000)) == 1500


async def test_init_user_pages_backwards(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    user = await factory.user()
    mock_artists(spotify_api)
    pages = {
        None: recently_played_page(
            [
                play_item(sp_track(1, artist=1), "2026-12-30T10:00:00.000Z"),
                play_item(sp_track(2, artist=2), "2026-12-30T09:00:00.000Z"),
            ],
            next_=True,
            before="1767085200000",
        ),
        "1767085200000": recently_played_page(
            [play_item(sp_track(3, artist=1, album=1), "2026-12-30T08:00:00.000Z")]
        ),
    }
    route = spotify_api.get("/me/player/recently-played").mock(
        side_effect=lambda req: httpx.Response(200, json=pages[req.url.params.get("before")])
    )

    service = SyncService(session, SpotifyClient(user.token))
    added = await service.init_user(user.userid)

    assert added == 3
    assert [c.request.url.params.get("before") for c in route.calls] == [None, "1767085200000"]
    assert await count(session, Play) == 3
    assert await count(session, Song) == 3
    assert await count(session, Artist) == 2
    assert await count(session, Album) == 2  # track 3 is on album 1
    assert len(service.new_songids) == 3
    song = (
        await session.execute(select(Song).where(Song.uri == "spotify:track:track2"))
    ).scalar_one()
    assert (song.name, song.duration_ms, song.explicit) == ("Track 2", 200_002, True)
    # the track objects from recently-played are used directly: no /tracks lookups
    assert not any("/tracks/" in str(c.request.url) for c in spotify_api.calls)


async def test_incremental_sync_uses_after_cursor(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    user = await factory.user()
    song = await factory.song("Old")
    last = datetime(2026, 12, 30, 7, 30, 0, 250000)
    await factory.plays(user, song, [datetime(2026, 12, 29), last])
    mock_artists(spotify_api)
    route = mock_recent(spotify_api, [play_item(sp_track(5), "2026-12-30T09:00:00.000Z")])

    added = await SyncService(session, SpotifyClient(user.token)).sync_user(user.userid)

    assert added == 1
    assert route.calls.last.request.url.params["after"] == str(to_ms(last))
    times = (await session.execute(select(Play.time).order_by(Play.time))).scalars().all()
    assert times[-1] == datetime(2026, 12, 30, 9)


async def test_sync_without_history_sends_no_after(
    factory: Factory, session: AsyncSession, spotify_api: respx.MockRouter
) -> None:
    user = await factory.user()
    route = mock_recent(spotify_api, [])
    assert await SyncService(session, SpotifyClient(user.token)).sync_user(user.userid) == 0
    assert "after" not in route.calls.last.request.url.params


async def test_sync_is_idempotent_and_safe_concurrently(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    user = await factory.user()
    mock_artists(spotify_api)
    items = [
        play_item(sp_track(n, artist=n % 2 + 1, album=n % 3), f"2026-12-30T0{n}:00:00.000Z")
        for n in range(1, 8)
    ]
    # the same track played again later is a second play
    items.append(play_item(sp_track(1, artist=2, album=1), "2026-12-30T09:30:00.000Z"))
    mock_recent(spotify_api, items)

    async def run() -> int:
        async with get_sessionmaker()() as s:
            return await SyncService(s, SpotifyClient(user.token)).sync_user(user.userid)

    first = await asyncio.gather(run(), run(), run())
    again = await run()

    assert sum(first) == 8
    assert again == 0
    assert await count(session, Play) == 8
    assert await count(session, Song) == 7
    assert await count(session, Artist) == 2
    assert await count(session, Album) == 3
    assert await count(session, ArtistGenre) == 4  # artist1: indie,pop / artist2: indie,rock


async def test_genres_are_deduplicated_and_linked(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    user = await factory.user()
    await factory.genre("indie")  # pre-existing genre gets reused
    await session.commit()
    mock_artists(spotify_api)
    mock_recent(
        spotify_api,
        [
            play_item(sp_track(1, artist=1), "2026-12-30T01:00:00.000Z"),
            play_item(sp_track(2, artist=2), "2026-12-30T02:00:00.000Z"),
            play_item(sp_track(3, artist=3), "2026-12-30T03:00:00.000Z"),
        ],
    )
    await SyncService(session, SpotifyClient(user.token)).sync_user(user.userid)

    names_ = (await session.execute(select(Genre.name).order_by(Genre.name))).scalars().all()
    assert names_ == ["indie", "pop", "rock"]
    rows = await session.execute(
        select(Artist.name, Genre.name)
        .join(ArtistGenre, ArtistGenre.artistid == Artist.artistid)
        .join(Genre, Genre.gid == ArtistGenre.gid)
        .order_by(Artist.name, Genre.name)
    )
    assert [tuple(r) for r in rows] == [
        ("Artist 1", "indie"),
        ("Artist 1", "pop"),
        ("Artist 2", "indie"),
        ("Artist 2", "rock"),
    ]


async def test_existing_catalog_rows_are_reused(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    user = await factory.user()
    song = await factory.song("Known")
    track = sp_track(1)
    track["uri"] = song.uri
    artists = mock_artists(spotify_api)
    mock_recent(spotify_api, [play_item(track, "2026-12-30T01:00:00Z")])

    assert await SyncService(session, SpotifyClient(user.token)).sync_user(user.userid) == 1
    assert await count(session, Song) == 1
    assert not artists.called


async def test_artist_lookup_failure_still_creates_artist(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    user = await factory.user()
    spotify_api.get(url__regex=r".*/artists/.*").mock(return_value=httpx.Response(403))
    mock_recent(spotify_api, [play_item(sp_track(1), "2026-12-30T01:00:00Z")])
    assert await SyncService(session, SpotifyClient(user.token)).sync_user(user.userid) == 1
    artist = (await session.execute(select(Artist))).scalar_one()
    assert artist.name == "Artist 1"
    assert await count(session, Genre) == 0


async def test_local_and_missing_tracks_are_skipped(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    user = await factory.user()
    mock_artists(spotify_api)
    local = sp_track(9, uri="spotify:local:abc", is_local=True)
    mock_recent(
        spotify_api,
        [
            play_item(local, "2026-12-30T01:00:00Z"),
            {"track": None, "played_at": "2026-12-30T02:00:00Z"},
            play_item(sp_track(1), "2026-12-30T03:00:00Z"),
        ],
    )
    assert await SyncService(session, SpotifyClient(user.token)).sync_user(user.userid) == 1


async def test_sync_warms_artwork_cache(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter
) -> None:
    user = await factory.user()
    mock_artists(spotify_api)
    mock_recent(spotify_api, [play_item(sp_track(1), "2026-12-30T01:00:00Z")])
    redis = await get_redis()
    spotify = SpotifyClient(user.token)
    await SyncService(session, spotify, Catalog(redis, spotify)).sync_user(user.userid)

    track = json.loads(await redis.get("catalog:spotify:track:track1"))
    assert track["image_url"] == "https://img/album1-640.jpg"
    album = json.loads(await redis.get("catalog:spotify:album:album1"))
    assert album["image_url"] == "https://img/album1-640.jpg"
    artist = json.loads(await redis.get("catalog:spotify:artist:artist1"))
    assert artist == {"image_url": "https://img/artist1.jpg", "genres": ["indie", "pop"]}


async def test_sync_task_refreshes_token_on_401_and_persists_it(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter, ctx: dict
) -> None:
    user = await factory.user()
    old_token = user.token
    mock_artists(spotify_api)
    rp = spotify_api.get("/me/player/recently-played").mock(
        side_effect=[
            httpx.Response(401, json={"error": {"status": 401, "message": "expired"}}),
            httpx.Response(
                200, json=recently_played_page([play_item(sp_track(1), "2026-12-30T01:00:00Z")])
            ),
        ]
    )
    token = spotify_api.post(f"{ACCOUNTS}/api/token").mock(
        return_value=token_response("fresh-token", "fresh-refresh")
    )

    assert await tasks.sync_user(ctx, user.userid) == 1

    assert token.called
    assert b"grant_type=refresh_token" in token.calls.last.request.content
    assert rp.calls[0].request.headers["Authorization"] == f"Bearer {old_token}"
    assert rp.calls[1].request.headers["Authorization"] == "Bearer fresh-token"
    await session.refresh(user)
    assert (user.token, user.refreshtoken) == ("fresh-token", "fresh-refresh")


async def test_sync_task_swallows_revoked_access(
    factory: Factory, spotify_api: respx.MockRouter, ctx: dict
) -> None:
    user = await factory.user()
    spotify_api.get("/me/player/recently-played").mock(return_value=httpx.Response(401))
    spotify_api.post(f"{ACCOUNTS}/api/token").mock(
        return_value=httpx.Response(400, json={"error": "invalid_grant"})
    )
    assert await tasks.sync_user(ctx, user.userid) == 0


async def test_sync_task_unknown_user(ctx: dict) -> None:
    assert await tasks.sync_user(ctx, 4242) == 0
    assert await tasks.init_user(ctx, 4242) == 0


async def test_init_task_queues_analysis_for_new_songs(
    session: AsyncSession, factory: Factory, spotify_api: respx.MockRouter, ctx: dict
) -> None:
    user = await factory.user()
    mock_artists(spotify_api)
    mock_recent(
        spotify_api,
        [
            play_item(sp_track(1), "2026-12-30T01:00:00Z"),
            play_item(sp_track(2), "2026-12-30T02:00:00Z"),
        ],
    )
    ctx["analyze_new_songs"] = True
    assert await tasks.init_user(ctx, user.userid) == 2

    jobs = await ctx["redis"].queued_jobs()
    assert sorted((j.function, j.args) for j in jobs) == [
        (names.ANALYZE_SONG, (1,)),
        (names.ANALYZE_SONG, (2,)),
    ]
