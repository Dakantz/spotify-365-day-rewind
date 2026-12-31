from datetime import datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import social
from app.services.social import taste_match
from app.services.stats import Window
from tests.factories import Factory
from tests.seed import END, START, World, seed_world


@pytest.fixture
async def world(factory: Factory) -> World:
    return await seed_world(factory)


def sid(uri: str) -> str:
    return uri.split(":")[-1]


async def test_leaderboard_public_only(session: AsyncSession, world: World) -> None:
    lb = await social.leaderboard(session, Window(START, END), world.bob, None)
    assert [(e.rank, e.user.name, e.plays, e.minutes, e.is_me) for e in lb] == [
        (1, "Alice", 7, 25, False),
        (2, "Bob", 3, 17, True),
    ]
    assert lb[0].user.id == world.alice.spotify_id
    assert len(await social.leaderboard(session, Window(START, END), world.bob, None, limit=1)) == 1


async def test_leaderboard_per_artist(session: AsyncSession, world: World) -> None:
    lb = await social.leaderboard(
        session, Window(START, END), world.carol, None, artist_id=sid(world.bonobo.uri)
    )
    # carol listened most (15 min) but is private
    assert [(e.user.name, e.minutes, e.is_me) for e in lb] == [
        ("Alice", 10, False),
        ("Bob", 5, False),
    ]
    assert (
        await social.leaderboard(session, Window(START, END), world.bob, None, artist_id="x") == []
    )
    daft = await social.leaderboard(
        session, Window(START, END), world.bob, None, artist_id=sid(world.daft.uri)
    )
    assert [e.user.name for e in daft] == ["Bob"]


async def test_search_users(session: AsyncSession, world: World, factory: Factory) -> None:
    await factory.user("Bobby_Tables", public=True)
    await factory.user("Robert", public=True)
    assert [u.name for u in await social.search_users(session, "bob", None)] == [
        "Bob",
        "Bobby_Tables",
    ]
    assert [u.name for u in await social.search_users(session, "O", None)] == [
        "Bob",
        "Bobby_Tables",
        "Robert",
    ]  # Carol is private
    assert await social.search_users(session, "carol", None) == []
    assert [u.name for u in await social.search_users(session, "_", None)] == ["Bobby_Tables"]
    assert await social.search_users(session, "%", None) == []
    assert await social.search_users(session, "  ", None) == []


async def test_visibility(session: AsyncSession, world: World) -> None:
    assert await social.visible_user(session, world.alice, world.carol.spotify_id) is None
    assert await social.visible_user(session, world.carol, world.carol.spotify_id) is not None
    assert await social.visible_user(session, world.carol, world.bob.spotify_id) is not None
    assert await social.visible_user(session, world.carol, "nobody") is None


async def test_profile(session: AsyncSession, world: World) -> None:
    p = await social.profile(session, world.alice, Window(START, END), None, limit=2)
    assert p.user.name == "Alice"
    assert [a.artist.name for a in p.top_artists] == ["Aurora", "Bonobo"]
    assert [t.track.name for t in p.top_tracks] == ["Kerala", "Runaway"]
    assert [r.played_at for r in p.recent] == [datetime(2026, 3, 5, 23), datetime(2026, 3, 5, 10)]
    assert p.minutes_30d == 0  # seed data is far from "now"


async def test_compare(session: AsyncSession, world: World) -> None:
    c = await social.compare(session, world.alice, world.bob, Window(START, END), None)
    assert (c.me.name, c.other.name) == ("Alice", "Bob")
    assert c.match == 34  # see test_taste_match_formula
    assert [(s.artist.name, s.my_minutes, s.their_minutes) for s in c.shared_artists] == [
        ("Bonobo", 10, 5)
    ]
    assert [(t.track.name, t.plays, t.minutes) for t in c.shared_tracks] == [("Kerala", 3, 15)]
    assert [a.name for a in c.only_me] == ["Aurora", "Caribou"]
    assert [a.name for a in c.only_them] == ["Daft"]


async def test_compare_identical_and_disjoint(session: AsyncSession, factory: Factory) -> None:
    a, b, c = [await factory.user(n, public=True) for n in ("A", "B", "C")]
    x = await factory.song("X")
    y = await factory.song("Y")
    z = await factory.song("Z")
    t = [datetime(2026, 3, 2, h) for h in range(3)]
    for u in (a, b):
        await factory.plays(u, x, t)
        await factory.plays(u, y, t[:1])
    await factory.plays(c, z, t)
    w = Window(START, END)
    same = await social.compare(session, a, b, w, None)
    assert same.match == 100 and len(same.shared_tracks) == 2 and same.only_me == []
    assert (await social.compare(session, a, a, w, None)).match == 100
    assert (await social.compare(session, a, c, w, None)).match == 0
    nobody = await social.compare(session, a, c, Window(datetime(2020, 1, 1), START), None)
    assert nobody.match == 0 and nobody.shared_artists == []


def test_taste_match_formula() -> None:
    assert taste_match({1: 13, 2: 10, 3: 2}, {2: 5, 4: 12}) == round(
        100 * (10**0.5 * 5**0.5) / (25**0.5 * 17**0.5)
    )
    assert taste_match({1: 4}, {1: 400}) == 100  # proportional taste is a full match
    assert taste_match({}, {1: 1}) == 0
