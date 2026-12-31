"""Worker side: track resolution, de-duplication and the end-to-end import job."""

import io
from datetime import datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import get_redis
from app.imports import store
from app.imports.parse import parse_uploads
from app.imports.service import ms_to_dt, pick_search_result
from app.jobs import tasks
from app.models import Play, Song, User
from tests.factories import Factory
from tests.imports.conftest import SpotifyStub, as_json, basic, ext, make_zip, track_obj
from tests.jobs.conftest import token_response


async def start(user: User, files: dict[str, bytes]) -> str:
    parsed = parse_uploads([(n, io.BytesIO(d)) for n, d in files.items()])
    return await store.create(await get_redis(), user.userid, parsed)


async def run(import_id: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=5) as http:
        await tasks.import_history({"http": http, "redis": await get_redis()}, import_id)
    status = await store.get(await get_redis(), import_id)
    assert status is not None
    return status


async def plays_of(session: AsyncSession, user: User) -> list[tuple[datetime, str]]:
    userid = user.userid
    rows = await session.execute(
        select(Play.time, Song.uri)
        .join(Song, Song.songid == Play.songid)
        .where(Play.userid == userid)
        .order_by(Play.time)
    )
    return [tuple(r) for r in rows.all()]  # type: ignore[misc]


def test_pick_search_result() -> None:
    a = track_obj(1, name="Song", artist_name="Band")
    b = track_obj(2, name="Song - Remastered 2011", artist_name="Band")
    c = track_obj(3, name="Song", artist_name="Cover Band")
    assert pick_search_result([c, b, a], "song", "BAND") is a
    assert pick_search_result([c, b], "Song", "Band") is b
    assert pick_search_result([c], "Song", "Band") is None
    assert pick_search_result([], "Song", "Band") is None


async def test_extended_import_end_to_end(
    session: AsyncSession, factory: Factory, spotify: SpotifyStub
) -> None:
    user = await factory.user()
    known = await factory.song("Known")
    spotify.tracks({"track5": track_obj(5, artist=2)})
    entries = [
        ext("2024-03-01T10:00:00Z", known.uri),
        ext("2024-03-01T10:04:00Z", "spotify:track:track5"),
        ext("2024-03-01T10:08:00Z", "spotify:track:track5"),
        ext("2024-03-01T10:12:00Z", "spotify:track:gone"),  # 404 -> unresolved
        ext("2024-03-01T10:13:00Z", known.uri, ms=5_000),  # too short
    ]
    import_id = await start(
        user,
        {
            "export.zip": make_zip(
                {
                    "Spotify Extended Streaming History/Streaming_History_Audio_2024.json": as_json(
                        entries
                    )
                }
            )
        },
    )
    status = await run(import_id)
    assert status["state"] == "done", status
    assert status["kind"] == "extended" and status["finished_at"]
    assert (status["plays"], status["skipped_short"]) == (4, 1)
    assert (status["tracks_total"], status["tracks_resolved"], status["tracks_unresolved"]) == (
        3,
        2,
        1,
    )
    assert (status["plays_imported"], status["plays_unresolved"], status["plays_existing"]) == (
        3,
        1,
        0,
    )
    assert status["plays_processed"] == 4
    # the known song is never looked up; the unknown ones once each
    looked_up = spotify.paths("/v1/tracks/")
    assert sorted(looked_up) == ["/v1/tracks/gone", "/v1/tracks/track5"]
    assert await plays_of(session, user) == [
        (datetime(2024, 3, 1, 10, 0), known.uri),
        (datetime(2024, 3, 1, 10, 4), "spotify:track:track5"),
        (datetime(2024, 3, 1, 10, 8), "spotify:track:track5"),
    ]
    new_song = (
        await session.execute(select(Song).where(Song.uri == "spotify:track:track5"))
    ).scalar_one()
    assert new_song.name == "Track 5" and new_song.duration_ms == 200_005
    # payload is dropped once done
    assert await (await get_redis()).get(store.data_key(import_id)) is None


async def test_dedupe_against_synced_plays_and_reimport(
    session: AsyncSession, factory: Factory
) -> None:
    user = await factory.user()
    other = await factory.user("Bob")
    song = await factory.song("S", duration_ms=100_000)
    base = datetime(2024, 5, 1, 12, 0, 0)
    # synced plays: 40 s off from the first export entry; another user's play does not count
    await factory.plays(user, song, [base + timedelta(seconds=40)])
    await factory.plays(other, song, [base + timedelta(minutes=10)])
    entries = [
        ext("2024-05-01T12:00:00Z", song.uri),  # within 90 s of the synced play -> existing
        ext("2024-05-01T12:05:00Z", song.uri),  # new
        ext("2024-05-01T12:10:00Z", song.uri),  # new (only Bob has a play here)
    ]
    first = await run(await start(user, {"Streaming_History_Audio_0.json": as_json(entries)}))
    assert (first["plays_imported"], first["plays_existing"]) == (2, 1)
    assert [t for t, _ in await plays_of(session, user)] == [
        base + timedelta(seconds=40),
        base + timedelta(minutes=5),
        base + timedelta(minutes=10),
    ]
    # importing the same export again adds nothing
    again = await run(await start(user, {"Streaming_History_Audio_0.json": as_json(entries)}))
    assert (again["state"], again["plays_imported"], again["plays_existing"]) == ("done", 0, 3)


async def test_basic_import_resolves_by_db_then_search(
    session: AsyncSession, factory: Factory, spotify: SpotifyStub
) -> None:
    user = await factory.user()
    band = await factory.artist("The Band")
    known = await factory.song("Old Hit", band)
    queries: list[str] = []

    def search(request: httpx.Request) -> httpx.Response:
        q = request.url.params["q"]
        queries.append(q)
        items = []
        if "New Song" in q:
            items = [
                track_obj(7, artist=3, name="New Song", artist_name="Cover Band"),
                track_obj(8, artist=4, name="New Song", artist_name="Other"),
            ]
        return httpx.Response(200, json={"tracks": {"items": items}})

    spotify.on("GET", r"/v1/search", search)
    entries = [
        basic("2023-01-01 10:00", "the band", "old hit"),  # matched in the DB (case-insensitive)
        basic("2023-01-01 10:05", "Other", "New Song"),
        basic("2023-01-01 10:10", "Other", "New Song"),  # searched only once
        basic("2023-01-01 10:15", "Nobody", 'Unknown "Thing"'),
    ]
    status = await run(await start(user, {"StreamingHistory_music_0.json": as_json(entries)}))
    assert status["state"] == "done", status
    assert status["kind"] == "basic"
    assert (status["tracks_total"], status["tracks_resolved"], status["tracks_unresolved"]) == (
        3,
        2,
        1,
    )
    assert (status["plays_imported"], status["plays_unresolved"]) == (3, 1)
    assert sorted(queries) == [
        'track:"New Song" artist:"Other"',
        'track:"Unknown Thing" artist:"Nobody"',
    ]
    assert [u for _, u in await plays_of(session, user)] == [
        known.uri,
        "spotify:track:track8",
        "spotify:track:track8",
    ]


async def test_token_refresh_on_401(
    session: AsyncSession, factory: Factory, spotify: SpotifyStub
) -> None:
    user = await factory.user()
    spotify.on("POST", r"/api/token", lambda r: token_response("fresh"))

    def track(request: httpx.Request, tid: str) -> httpx.Response:
        if request.headers["Authorization"] != "Bearer fresh":
            return httpx.Response(401, json={"error": {"status": 401}})
        return httpx.Response(200, json=track_obj(9))

    spotify.on("GET", r"/v1/tracks/(\w+)", track)
    status = await run(
        await start(
            user,
            {
                "Streaming_History_Audio_0.json": as_json(
                    [ext("2024-01-01T00:00:00Z", "spotify:track:track9")]
                )
            },
        )
    )
    assert (status["state"], status["plays_imported"]) == ("done", 1)
    assert len(spotify.paths("/api/token")) == 1
    userid = user.userid
    session.expire_all()
    refreshed = await session.get(User, userid)
    assert refreshed is not None and refreshed.token == "fresh"


async def test_revoked_authorization_fails_the_import(
    factory: Factory, spotify: SpotifyStub
) -> None:
    user = await factory.user()
    spotify.on("GET", r"/v1/tracks/(\w+)", lambda r, tid: httpx.Response(401, json={}))
    status = await run(
        await start(
            user,
            {
                "Streaming_History_Audio_0.json": as_json(
                    [ext("2024-01-01T00:00:00Z", "spotify:track:x")]
                )
            },
        )
    )
    assert status["state"] == "failed"
    assert "log in again" in status["error"]


async def test_expired_payload_fails(factory: Factory) -> None:
    user = await factory.user()
    import_id = await start(
        user,
        {
            "Streaming_History_Audio_0.json": as_json(
                [ext("2024-01-01T00:00:00Z", "spotify:track:x")]
            )
        },
    )
    await store.drop_records(await get_redis(), import_id)
    status = await run(import_id)
    assert status["state"] == "failed" and "expired" in status["error"]


async def test_large_import_is_batched(session: AsyncSession, factory: Factory) -> None:
    user = await factory.user()
    song = await factory.song("Loop")
    start_ms = 1_700_000_000_000
    entries = [
        ext(ms_to_dt(start_ms + i * 240_000).isoformat() + "Z", song.uri) for i in range(2_500)
    ]
    status = await run(await start(user, {"Streaming_History_Audio_0.json": as_json(entries)}))
    assert (status["state"], status["plays_imported"], status["plays_processed"]) == (
        "done",
        2500,
        2500,
    )
    count = (await session.execute(select(func.count()).select_from(Play))).scalar_one()
    assert count == 2500
