from dataclasses import replace
from datetime import date, datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Album, Song
from app.services import stats
from app.services.stats import Window, persona_for_hour
from app.spotify.catalog import Catalog
from tests.factories import Factory
from tests.seed import END, START, World, dt, seed_world


@pytest.fixture
async def world(factory: Factory) -> World:
    return await seed_world(factory)


# -- summary ----------------------------------------------------------------------------------


async def test_summary_me(session: AsyncSession, world: World) -> None:
    s = await stats.summary(session, world.window(world.alice))
    assert (s.plays, s.minutes) == (7, 25.0)
    assert (s.unique_tracks, s.unique_artists, s.unique_albums) == (4, 3, 4)
    assert s.active_days == 4
    assert s.avg_minutes_per_active_day == 6.25
    assert s.new_artists == 1  # Aurora; Bonobo was heard on 02-25, Caribou in 2025
    assert s.explicit_share == pytest.approx(1 / 7, abs=1e-4)
    assert s.avg_track_minutes == pytest.approx(25 / 7, abs=0.01)
    assert s.previous is not None
    assert (s.previous.plays, s.previous.minutes) == (1, 5.0)
    assert (s.start, s.end) == (START, END)


async def test_summary_global_and_empty(session: AsyncSession, world: World) -> None:
    g = await stats.summary(session, world.window(None))
    assert (g.plays, g.minutes) == (13, 25 + 17 + 15)
    assert g.unique_artists == 4
    assert g.active_days == 5
    # globally, Aurora and Daft were first heard in the window
    assert g.new_artists == 2

    empty = await stats.summary(session, Window(datetime(2020, 1, 1), datetime(2020, 2, 1), 1))
    assert (empty.plays, empty.minutes, empty.active_days) == (0, 0.0, 0)
    assert empty.explicit_share == 0.0 and empty.avg_minutes_per_active_day == 0.0
    assert empty.previous is not None and empty.previous.plays == 0


async def test_active_days_follow_timezone(session: AsyncSession, world: World) -> None:
    # In Tokyo (+9) alice's 23:xx plays move to the next day: 03-01, 03-02, 03-03, 03-04, 03-05,
    # 03-06 (03-02 20:00 UTC -> 03-03 05:00 JST; 03-05 10:00 -> 19:00 same day)
    s = await stats.summary(session, world.window(world.alice, "Asia/Tokyo"))
    assert s.active_days == 6


# -- timeline ---------------------------------------------------------------------------------


async def test_timeline_day_zero_filled(session: AsyncSession, world: World) -> None:
    t = await stats.timeline(session, world.window(world.alice), "day")
    assert [p.start.date() for p in t.points] == [date(2026, 3, d) for d in range(1, 8)]
    assert [p.plays for p in t.points] == [2, 2, 1, 0, 2, 0, 0]
    assert [p.minutes for p in t.points] == [6, 7, 5, 0, 7, 0, 0]


async def test_timeline_scales(session: AsyncSession, world: World) -> None:
    w = Window(datetime(2025, 5, 15), datetime(2026, 3, 8), world.alice.userid)
    months = (await stats.timeline(session, w, "month")).points
    assert len(months) == 11  # May 2025 .. Mar 2026
    assert months[0].start == datetime(2025, 5, 1) and months[-1].start == datetime(2026, 3, 1)
    assert [m.plays for m in months if m.plays] == [1, 1, 7]
    assert sum(m.minutes for m in months) == 2 + 5 + 25

    weeks = (await stats.timeline(session, world.window(world.alice), "week")).points
    # 2026-03-01 is a Sunday -> its week starts Monday 02-23
    assert [p.start for p in weeks] == [datetime(2026, 2, 23), datetime(2026, 3, 2)]
    assert [p.plays for p in weeks] == [2, 5]

    w = Window(dt("2026-03-01", "07:30"), dt("2026-03-01", "10:00"), world.alice.userid)
    hours = (await stats.timeline(session, w, "hour")).points
    assert [(p.start.hour, p.plays) for p in hours] == [(7, 0), (8, 2), (9, 0)]


async def test_timeline_exclusive_end_and_tz(session: AsyncSession, world: World) -> None:
    w = Window(datetime(2026, 3, 1), datetime(2026, 4, 1), world.alice.userid)
    assert len((await stats.timeline(session, w, "month")).points) == 1

    tokyo = await stats.timeline(session, world.window(world.alice, "Asia/Tokyo"), "day")
    # local days 03-01 09:00 .. 03-08 09:00 JST
    assert tokyo.points[0].start == datetime(2026, 3, 1)
    assert tokyo.points[-1].start == datetime(2026, 3, 8)
    by_day = {p.start.day: p.plays for p in tokyo.points}
    assert by_day == {1: 2, 2: 1, 3: 1, 4: 1, 5: 1, 6: 1, 7: 0, 8: 0}


async def test_timeline_global(session: AsyncSession, world: World) -> None:
    t = await stats.timeline(session, world.window(None), "day")
    assert [p.plays for p in t.points] == [2, 3, 2, 4, 2, 0, 0]


# -- top lists --------------------------------------------------------------------------------


async def test_top_tracks(session: AsyncSession, world: World) -> None:
    top = await stats.top_tracks(session, world.window(world.alice), None)
    assert [(t.rank, t.track.name, t.plays, t.minutes) for t in top] == [
        (1, "Kerala", 2, 10.0),
        (2, "Runaway", 3, 9.0),
        (3, "Queendom", 1, 4.0),
        (4, "Odessa", 1, 2.0),
    ]
    t = top[0].track
    assert t.id == world.s3.uri.split(":")[-1] and t.artist_name == "Bonobo"
    assert t.album_name == "Kerala (album)" and t.duration_ms == 300_000 and t.image_url is None

    page = await stats.top_tracks(session, world.window(world.alice), None, limit=2, offset=1)
    assert [(t.rank, t.track.name) for t in page] == [(2, "Runaway"), (3, "Queendom")]


async def test_top_ties_break_by_plays_then_id(session: AsyncSession, factory: Factory) -> None:
    u = await factory.user("Tie")
    a = await factory.artist("A")
    long = await factory.song("Long", a, duration_ms=240_000)  # 1 play = 4 min
    short = await factory.song("Short", a, duration_ms=120_000)  # 2 plays = 4 min
    same1 = await factory.song("Same1", a, duration_ms=60_000)
    same2 = await factory.song("Same2", a, duration_ms=60_000)
    await factory.plays(u, long, [dt("2026-03-02")])
    await factory.plays(u, short, [dt("2026-03-02"), dt("2026-03-03")])
    await factory.plays(u, same2, [dt("2026-03-04")])
    await factory.plays(u, same1, [dt("2026-03-04")])
    top = await stats.top_tracks(session, Window(START, END, u.userid), None)
    assert [t.track.name for t in top] == ["Short", "Long", "Same1", "Same2"]


async def test_top_artists_and_albums(session: AsyncSession, world: World) -> None:
    top = await stats.top_artists(session, world.window(world.alice), None)
    assert [(a.artist.name, a.plays, a.minutes) for a in top] == [
        ("Aurora", 4, 13.0),
        ("Bonobo", 2, 10.0),
        ("Caribou", 1, 2.0),
    ]
    assert sorted(top[0].artist.genres) == ["indie", "pop"]

    glob = await stats.top_artists(session, world.window(None), None, limit=2)
    assert [(a.artist.name, a.minutes) for a in glob] == [("Bonobo", 30.0), ("Aurora", 13.0)]

    albums = await stats.top_albums(session, world.window(world.alice), None)
    assert [a.album.name for a in albums] == [
        "Kerala (album)",
        "Runaway (album)",
        "Queendom (album)",
        "Odessa (album)",
    ]
    assert albums[0].album.artist_name == "Bonobo"


async def test_top_albums_groups_tracks(
    session: AsyncSession, factory: Factory, world: World
) -> None:
    # put a second Aurora track on the s1 album -> that album now has 3 + 1 plays
    s2 = await session.get(Song, world.s2.songid)
    assert s2 is not None
    s2.albumid = world.s1.albumid
    await session.commit()
    albums = await stats.top_albums(session, world.window(world.alice), None)
    assert [(a.album.name, a.plays, a.minutes) for a in albums][:2] == [
        ("Runaway (album)", 4, 13.0),
        ("Kerala (album)", 2, 10.0),
    ]
    assert await session.get(Album, world.s2.albumid) is not None


async def test_top_genres(session: AsyncSession, world: World) -> None:
    g = await stats.top_genres(session, world.window(world.alice))
    assert [(x.rank, x.genre, x.plays, x.minutes, x.share) for x in g] == [
        (1, "indie", 5, 15.0, 0.6),
        (2, "pop", 4, 13.0, 0.52),
        (3, "electronic", 3, 12.0, 0.48),
    ]
    page = await stats.top_genres(session, world.window(world.alice), limit=1, offset=2)
    assert [(x.rank, x.genre) for x in page] == [(3, "electronic")]
    # bob: Daft (no genre, 12 min) counts in the total -> electronic = 5 / 17
    bob = await stats.top_genres(session, world.window(world.bob))
    assert [(x.genre, x.share) for x in bob] == [("electronic", round(5 / 17, 4))]


async def test_artwork_from_catalog_cache(session: AsyncSession, world: World) -> None:
    from app.core.redis import get_redis

    cat = Catalog(await get_redis())  # no spotify client: cache only
    album_uri = (await session.get(Album, world.s3.albumid)).uri  # type: ignore[union-attr]
    await cat.remember(album_uri, {"image_url": "https://img/kerala.jpg"})
    await cat.remember(world.bonobo.uri, {"image_url": "https://img/bonobo.jpg"})
    top = await stats.top_tracks(session, world.window(world.alice), cat, limit=2)
    assert [t.track.image_url for t in top] == ["https://img/kerala.jpg", None]
    artists = await stats.top_artists(session, world.window(world.alice), cat)
    assert {a.artist.name: a.artist.image_url for a in artists}["Bonobo"] == (
        "https://img/bonobo.jpg"
    )


# -- recent -----------------------------------------------------------------------------------


async def test_recent(session: AsyncSession, world: World) -> None:
    r = await stats.recent(session, world.alice.userid, None, limit=3)
    assert [(p.played_at, p.track.name) for p in r] == [
        (dt("2026-03-05", "23:00"), "Kerala"),
        (dt("2026-03-05", "10:00"), "Odessa"),
        (dt("2026-03-03", "23:30"), "Kerala"),
    ]
    older = await stats.recent(session, world.alice.userid, None, before=dt("2026-03-01", "08:10"))
    assert [p.played_at for p in older] == [
        dt("2026-03-01", "08:00"),
        dt("2026-02-25"),
        dt("2025-06-01"),
    ]


# -- rhythm -----------------------------------------------------------------------------------


async def test_rhythm_utc(session: AsyncSession, world: World) -> None:
    r = await stats.rhythm(session, world.window(world.alice))
    assert r.heatmap[6][8] == 6  # Sunday 08h: two plays of Runaway
    assert r.heatmap[0][9] == 3 and r.heatmap[0][20] == 4
    assert r.heatmap[1][23] == 5 and r.heatmap[3][23] == 5 and r.heatmap[3][10] == 2
    assert sum(map(sum, r.heatmap)) == 25
    assert {h: m for h, m in enumerate(r.by_hour) if m} == {8: 6, 9: 3, 10: 2, 20: 4, 23: 10}
    assert r.by_weekday == [7, 5, 0, 7, 0, 0, 6]
    assert r.peak_hour == 23 and r.persona == "night_owl"
    assert r.peak_weekday == 0  # tie Monday/Thursday -> first
    assert r.tz == "UTC"


async def test_rhythm_tz_shift(session: AsyncSession, world: World) -> None:
    r = await stats.rhythm(session, world.window(world.alice, "Asia/Tokyo"))
    assert {h: m for h, m in enumerate(r.by_hour) if m} == {5: 4, 8: 10, 17: 6, 18: 3, 19: 2}
    assert r.peak_hour == 8 and r.persona == "early_bird"
    assert r.heatmap[2][8] == 5  # Tue 23:30 UTC -> Wed 08:30 JST
    assert r.tz == "Asia/Tokyo"


async def test_rhythm_empty(session: AsyncSession, world: World) -> None:
    r = await stats.rhythm(session, Window(datetime(2020, 1, 1), datetime(2020, 1, 2), 1))
    assert r.peak_hour is None and r.persona is None and r.peak_weekday is None
    assert len(r.heatmap) == 7 and all(len(row) == 24 for row in r.heatmap)


@pytest.mark.parametrize(
    ("hour", "persona"),
    [(4, "night_owl"), (5, "early_bird"), (10, "early_bird"), (11, "daytime"), (16, "daytime")]
    + [(17, "evening"), (21, "evening"), (22, "night_owl"), (0, "night_owl")],
)
def test_persona_boundaries(hour: int, persona: str) -> None:
    assert persona_for_hour(hour) == persona


# -- calendar / streaks / repeats / discoveries -----------------------------------------------


async def test_calendar(session: AsyncSession, world: World) -> None:
    c = await stats.calendar(session, world.alice.userid, 2026, "UTC")
    assert [(d.date, d.plays, d.minutes) for d in c.days] == [
        (date(2026, 2, 25), 1, 5.0),
        (date(2026, 3, 1), 2, 6.0),
        (date(2026, 3, 2), 2, 7.0),
        (date(2026, 3, 3), 1, 5.0),
        (date(2026, 3, 5), 2, 7.0),
    ]
    assert c.max_minutes == 7.0 and c.total_minutes == 30.0
    assert (await stats.calendar(session, world.alice.userid, 2025, "UTC")).total_minutes == 2.0
    empty = await stats.calendar(session, world.alice.userid, 2024, "UTC")
    assert empty.days == [] and empty.max_minutes == 0


async def test_calendar_year_boundary_in_tz(session: AsyncSession, factory: Factory) -> None:
    u = await factory.user("NewYear")
    s = await factory.song("Auld", duration_ms=60_000)
    await factory.plays(u, s, [datetime(2025, 12, 31, 20, 0)])  # = 2026-01-01 05:00 in Tokyo
    assert len((await stats.calendar(session, u.userid, 2025, "UTC")).days) == 1
    tokyo = await stats.calendar(session, u.userid, 2026, "Asia/Tokyo")
    assert [d.date for d in tokyo.days] == [date(2026, 1, 1)]
    assert (await stats.calendar(session, u.userid, 2025, "Asia/Tokyo")).days == []


async def test_streaks(session: AsyncSession, world: World) -> None:
    uid = world.alice.userid
    s = await stats.streaks(session, uid, "UTC", today=date(2026, 3, 6))
    assert s.longest is not None
    assert (s.longest.start, s.longest.end, s.longest.length) == (
        date(2026, 3, 1),
        date(2026, 3, 3),
        3,
    )
    assert s.current is not None and (s.current.start, s.current.length) == (date(2026, 3, 5), 1)
    # last play today also counts
    assert (await stats.streaks(session, uid, "UTC", today=date(2026, 3, 5))).current is not None
    # two days later the streak is broken
    assert (await stats.streaks(session, uid, "UTC", today=date(2026, 3, 7))).current is None


async def test_streaks_edge_cases(session: AsyncSession, factory: Factory) -> None:
    u = await factory.user("Streaky")
    s = await factory.song("X", duration_ms=60_000)
    none = await stats.streaks(session, u.userid, "UTC", today=date(2026, 1, 1))
    assert none.current is None and none.longest is None
    # several plays a day count once; month boundary is consecutive; ties -> most recent run
    await factory.plays(
        u, s, [datetime(2026, 1, 31, h) for h in (1, 2, 3)] + [datetime(2026, 2, 1, 5)]
    )
    await factory.plays(u, s, [datetime(2026, 2, 10, 1), datetime(2026, 2, 11, 1)])
    r = await stats.streaks(session, u.userid, "UTC", today=date(2026, 2, 12))
    assert r.longest is not None and r.longest.start == date(2026, 2, 10) and r.longest.length == 2
    assert r.current == r.longest
    # in UTC-8 the 01:00-03:00 plays fall on Jan 30, 05:00 on Jan 31 -> still a 2 day run
    la = await stats.streaks(session, u.userid, "America/Los_Angeles", today=date(2026, 3, 1))
    assert la.current is None and la.longest is not None
    assert la.longest.start == date(2026, 2, 9)


async def test_repeats(session: AsyncSession, world: World) -> None:
    r = await stats.repeats(session, world.window(world.alice), None)
    assert [(x.track.name, x.date, x.plays) for x in r] == [("Runaway", date(2026, 3, 1), 2)]
    carol = await stats.repeats(session, world.window(world.carol), None)
    assert [(x.track.name, x.plays) for x in carol] == [("Kerala", 3)]
    assert await stats.repeats(session, world.window(world.bob), None) == []
    glob = await stats.repeats(session, world.window(None), None, limit=1)
    assert [(x.track.name, x.plays) for x in glob] == [("Kerala", 3)]


async def test_discoveries(session: AsyncSession, world: World) -> None:
    d = await stats.discoveries(session, world.window(world.alice), None)
    assert d.count == 1
    assert [(x.artist.name, x.first_played, x.plays) for x in d.artists] == [
        ("Aurora", dt("2026-03-01", "08:00"), 4)
    ]
    bob = await stats.discoveries(session, world.window(world.bob), None, limit=1)
    assert bob.count == 2 and [x.artist.name for x in bob.artists] == ["Daft"]
    prev = await stats.discoveries(session, world.window(world.alice).previous(), None)
    assert prev.count == 1 and prev.artists[0].artist.name == "Bonobo"


# -- artist detail ----------------------------------------------------------------------------


async def test_artist_detail(session: AsyncSession, world: World) -> None:
    aid = world.bonobo.uri.split(":")[-1]
    d = await stats.artist_detail(session, world.window(world.alice), aid, None)
    assert d is not None
    assert (d.artist.name, d.plays, d.minutes, d.rank, d.share) == ("Bonobo", 2, 10.0, 2, 0.4)
    assert d.first_played == dt("2026-02-25") and d.last_played == dt("2026-03-05", "23:00")
    assert [p.start for p in d.timeline] == [datetime(2026, 3, 1)]
    assert [(t.track.name, t.plays) for t in d.top_tracks] == [("Kerala", 2)]
    # public listeners: alice 10 min, bob 5 min (carol is private)
    assert (d.listener_rank, d.listeners) == (1, 2)

    b = await stats.artist_detail(session, world.window(world.bob), aid, None)
    assert b is not None and (b.listener_rank, b.listeners, b.rank) == (2, 2, 2)
    # private carol still sees where she would stand
    c = await stats.artist_detail(session, world.window(world.carol), aid, None)
    assert c is not None and (c.listener_rank, c.listeners, c.share) == (1, 2, 1.0)


async def test_artist_detail_not_listened_and_unknown(session: AsyncSession, world: World) -> None:
    aid = world.daft.uri.split(":")[-1]
    d = await stats.artist_detail(session, world.window(world.alice), aid, None)
    assert d is not None
    assert (d.plays, d.minutes, d.rank, d.listener_rank, d.listeners) == (0, 0, None, None, 1)
    assert d.first_played is None and d.top_tracks == []
    assert all(p.plays == 0 for p in d.timeline)
    assert await stats.artist_detail(session, world.window(world.alice), "nope", None) is None


async def test_window_previous() -> None:
    w = Window(datetime(2026, 3, 8), datetime(2026, 3, 15), 1, "UTC")
    assert replace(w.previous(), userid=1) == Window(
        datetime(2026, 3, 1), datetime(2026, 3, 8), 1, "UTC"
    )
