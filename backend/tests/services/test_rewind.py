from datetime import date, datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.services import rewind
from app.services.stats import Window
from tests.factories import Factory
from tests.seed import END, START, World, seed_world

FULL = [
    "intro",
    "minutes",
    "top_artist",
    "top_artists",
    "top_track",
    "top_tracks",
    "genres",
    "persona",
    "peak_day",
    "streak",
    "discoveries",
    "on_repeat",
    "outro",
]


@pytest.fixture
async def world(factory: Factory) -> World:
    return await seed_world(factory)


async def test_full_story(session: AsyncSession, world: World) -> None:
    r = await rewind.build(session, world.alice, world.window(world.alice), None, now=END)
    assert [s.kind for s in r.slides] == FULL
    s = {slide.kind: slide for slide in r.slides}
    assert s["intro"].user_name == "Alice"  # type: ignore[union-attr]
    m = s["minutes"]
    assert (m.minutes, m.plays, m.days_equivalent, m.previous_minutes) == (25, 7, 0.02, 5)  # type: ignore[union-attr]
    ta = s["top_artist"]
    assert (ta.artist.name, ta.plays, ta.minutes, ta.share) == ("Aurora", 4, 13, 0.52)  # type: ignore[union-attr]
    assert len(s["top_artists"].artists) == 3  # type: ignore[union-attr]
    tt = s["top_track"]
    assert tt.track.name == "Kerala" and tt.first_played == datetime(2026, 2, 25, 12)  # type: ignore[union-attr]
    assert [t.track.name for t in s["top_tracks"].tracks] == [  # type: ignore[union-attr]
        "Kerala",
        "Runaway",
        "Queendom",
        "Odessa",
    ]
    assert [g.genre for g in s["genres"].genres] == ["indie", "pop", "electronic"]  # type: ignore[union-attr]
    p = s["persona"]
    assert (p.persona, p.peak_hour, len(p.by_hour)) == ("night_owl", 23, 24)  # type: ignore[union-attr]
    pd = s["peak_day"]
    # 03-02 and 03-05 both have 7 minutes -> earlier day; top track by plays then minutes
    assert (pd.date, pd.minutes, pd.plays) == (date(2026, 3, 2), 7, 2)  # type: ignore[union-attr]
    assert pd.top_track is not None and pd.top_track.name == "Queendom"  # type: ignore[union-attr]
    st = s["streak"]
    assert (st.longest.start, st.longest.length, st.active_days, st.total_days) == (  # type: ignore[union-attr]
        date(2026, 3, 1),
        3,
        4,
        7,
    )
    d = s["discoveries"]
    assert d.count == 1 and [a.name for a in d.highlight] == ["Aurora"]  # type: ignore[union-attr]
    rep = s["on_repeat"]
    assert (rep.track.name, rep.date, rep.plays) == ("Runaway", date(2026, 3, 1), 2)  # type: ignore[union-attr]
    o = s["outro"]
    assert (o.minutes, o.top_artist.name, o.top_track.name, o.top_genre, o.persona) == (  # type: ignore[union-attr]
        25,
        "Aurora",
        "Kerala",
        "indie",
        "night_owl",
    )
    assert (r.start, r.end) == (START, END)


async def test_omits_slides_without_data(session: AsyncSession, world: World) -> None:
    bob = await rewind.build(session, world.bob, world.window(world.bob), None, now=END)
    assert [s.kind for s in bob.slides] == [k for k in FULL if k != "on_repeat"]
    disc = next(s for s in bob.slides if s.kind == "discoveries")
    assert disc.count == 2  # type: ignore[union-attr]
    minutes = next(s for s in bob.slides if s.kind == "minutes")
    assert minutes.previous_minutes is None  # type: ignore[union-attr]


async def test_single_play_and_empty(session: AsyncSession, factory: Factory) -> None:
    u = await factory.user("Solo")
    song = await factory.song("Only")  # artist without genres
    await factory.plays(u, song, [datetime(2026, 3, 3, 15)])
    r = await rewind.build(session, u, Window(START, END, u.userid), None, now=END)
    assert [s.kind for s in r.slides] == [
        "intro",
        "minutes",
        "top_artist",
        "top_track",
        "persona",
        "peak_day",
        "discoveries",
        "outro",
    ]
    empty = await rewind.build(
        session, u, Window(datetime(2020, 1, 1), datetime(2021, 1, 1), u.userid), None
    )
    assert [s.kind for s in empty.slides] == ["intro", "outro"]
    outro = empty.slides[-1]
    assert outro.minutes == 0 and outro.top_artist is None and outro.persona is None  # type: ignore[union-attr]


async def test_year_window_and_years(session: AsyncSession, world: World) -> None:
    w = rewind.year_window(world.alice.userid, 2026, "UTC")
    assert (w.start, w.end) == (datetime(2026, 1, 1), datetime(2027, 1, 1))
    r = await rewind.build(session, world.alice, w, None, title="Your 2026 rewind", now=END)
    assert r.title == "Your 2026 rewind" and r.slides[0].title == "Your 2026 rewind"  # type: ignore[union-attr]
    m = next(s for s in r.slides if s.kind == "minutes")
    assert (m.minutes, m.previous_minutes) == (30, 2)  # type: ignore[union-attr]
    st = next(s for s in r.slides if s.kind == "streak")
    assert (st.active_days, st.total_days) == (5, 66)  # type: ignore[union-attr]

    assert (await rewind.years(session, world.alice.userid)).years == [2026, 2025]
    assert (await rewind.years(session, world.carol.userid)).years == [2026]
    tokyo = rewind.year_window(world.alice.userid, 2026, "Asia/Tokyo")
    assert tokyo.start == datetime(2025, 12, 31, 15)
