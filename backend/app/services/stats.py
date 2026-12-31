"""Listening statistics.

Every function takes an :class:`AsyncSession` and a :class:`Window` (time range, user, time zone)
and aggregates in SQL with one query per statistic. ``Window.userid = None`` means "all users"
(``scope=global``). Minutes are ``sum(songs.duration_ms) / 60000`` (plays are counted as fully
listened, like the legacy backend did).
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime

from sqlalchemy import (
    Date,
    DateTime,
    Integer,
    Interval,
    Select,
    String,
    Subquery,
    bindparam,
    cast,
    desc,
    distinct,
    extract,
    func,
    literal,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Artist, ArtistGenre, Genre, Play, Song, User
from app.schemas.common import (
    DateRange,
    RankedAlbum,
    RankedArtist,
    RankedGenre,
    RankedTrack,
    RecentPlay,
    Scale,
)
from app.schemas.stats import (
    ArtistDetail,
    Calendar,
    CalendarDay,
    Discoveries,
    Discovery,
    PeriodTotals,
    Persona,
    RepeatDay,
    Rhythm,
    Streaks,
    Summary,
    Timeline,
    TimelinePoint,
)
from app.services.enrich import album_refs, artist_refs, track_refs
from app.services.timeutil import ONE_US, local_sql, to_local, year_bounds
from app.services.timeutil import today as local_today
from app.spotify.catalog import Catalog

MS_PER_MINUTE = 60_000


@dataclass(frozen=True, slots=True)
class Window:
    """Half-open time range ``[start, end)`` in naive UTC, plus who and in which time zone."""

    start: datetime
    end: datetime
    userid: int | None = None  # None = all users
    tz: str = "UTC"
    artist_ids: tuple[int, ...] | None = None  # restrict to these artists (artist detail)

    def previous(self) -> "Window":
        """The equally long window right before this one."""
        return replace(self, start=self.start - (self.end - self.start), end=self.start)


def minutes(ms: int | float | None) -> float:
    return round((ms or 0) / MS_PER_MINUTE, 2)


def ratio(a: float, b: float, digits: int = 4) -> float:
    return round(a / b, digits) if b else 0.0


# -- query building blocks ------------------------------------------------------------------


def window_filter(w: Window) -> list:
    """WHERE conditions for plays (joined with songs) inside the window."""
    conds = [Play.time >= w.start, Play.time < w.end]
    if w.userid is not None:
        conds.append(Play.userid == w.userid)
    if w.artist_ids is not None:
        conds.append(Song.artistid.in_(w.artist_ids))
    return conds


def _plays(*cols, w: Window) -> Select:
    """``SELECT cols FROM plays JOIN songs WHERE <window>``."""
    return (
        select(*cols)
        .select_from(Play)
        .join(Song, Song.songid == Play.songid)
        .where(*window_filter(w))
    )


def plays_sub(w: Window, *, scale: Scale | None = None) -> Subquery:
    """Plays in the window with local-time derived columns (``lt``, ``day``, ``hour``, ``dow``).

    Derived columns live in a subquery so outer queries can GROUP BY them (an expression with
    bound parameters, like the time zone, can't be repeated verbatim in GROUP BY).
    """
    lt = local_sql(Play.time, w.tz)
    cols = [
        Play.playid,
        Play.userid,
        Play.songid,
        Play.time,
        lt.label("lt"),
        cast(lt, Date).label("day"),
        cast(extract("hour", lt), Integer).label("hour"),
        (cast(extract("isodow", lt), Integer) - 1).label("dow"),  # Monday = 0
        Song.duration_ms.label("ms"),
        Song.artistid,
        Song.albumid,
        Song.explicit,
    ]
    if scale is not None:
        cols.append(func.date_trunc(scale, lt).label("bucket"))
    return _plays(*cols, w=w).subquery("p")


_TOTAL_MS = func.coalesce(func.sum(Song.duration_ms), 0)


# -- summary ----------------------------------------------------------------------------------


async def totals(session: AsyncSession, w: Window) -> PeriodTotals:
    n, ms = (await session.execute(_plays(func.count(), _TOTAL_MS, w=w))).one()
    return PeriodTotals(plays=n, minutes=minutes(ms))


async def summary(session: AsyncSession, w: Window) -> Summary:
    p = plays_sub(w)
    q = select(
        func.count(),
        func.coalesce(func.sum(p.c.ms), 0),
        func.count(distinct(p.c.songid)),
        func.count(distinct(p.c.artistid)),
        func.count(distinct(p.c.albumid)),
        func.count(distinct(p.c.day)),
        func.count().filter(p.c.explicit),
    )
    n, ms, tracks, artists, albums, days, explicit = (await session.execute(q)).one()
    mins = minutes(ms)
    return Summary(
        start=w.start,
        end=w.end,
        plays=n,
        minutes=mins,
        unique_tracks=tracks,
        unique_artists=artists,
        unique_albums=albums,
        active_days=days,
        avg_minutes_per_active_day=round(mins / days, 2) if days else 0.0,
        new_artists=await new_artist_count(session, w),
        explicit_share=ratio(explicit, n),
        avg_track_minutes=round(mins / n, 2) if n else 0.0,
        previous=await totals(session, w.previous()),
    )


def _first_plays(w: Window) -> Subquery:
    """Per artist: first-ever play (within the scope) and plays inside the window, for artists
    whose first-ever play falls inside the window."""
    first = func.min(Play.time)
    conds = [Play.time < w.end]
    if w.userid is not None:
        conds.append(Play.userid == w.userid)
    return (
        select(
            Song.artistid.label("artistid"),
            first.label("first_played"),
            func.count().filter(Play.time >= w.start).label("plays"),
        )
        .join(Song, Song.songid == Play.songid)
        .where(*conds)
        .group_by(Song.artistid)
        .having(first >= w.start)
        .subquery("first")
    )


async def new_artist_count(session: AsyncSession, w: Window) -> int:
    return (await session.execute(select(func.count()).select_from(_first_plays(w)))).scalar_one()


async def discoveries(
    session: AsyncSession, w: Window, catalog: Catalog | None, *, limit: int = 10
) -> Discoveries:
    """Artists heard for the first time in the window, most played first."""
    f = _first_plays(w)
    count = func.count().over().label("total")
    rows = (
        await session.execute(
            select(f.c.artistid, f.c.first_played, f.c.plays, count)
            .order_by(desc(f.c.plays), desc(f.c.first_played), f.c.artistid)
            .limit(limit)
        )
    ).all()
    if not rows:
        return Discoveries(count=0, artists=[])
    refs = await artist_refs(session, catalog, [r.artistid for r in rows])
    return Discoveries(
        count=rows[0].total,
        artists=[
            Discovery(artist=refs[r.artistid], first_played=r.first_played, plays=r.plays)
            for r in rows
        ],
    )


# -- timeline ---------------------------------------------------------------------------------


async def timeline(session: AsyncSession, w: Window, scale: Scale = "day") -> Timeline:
    """Buckets of ``scale`` in local time (``start`` is the bucket's naive local wall-clock time),
    ascending, zero-filled via ``generate_series``."""
    p = plays_sub(w, scale=scale)
    agg = (
        select(p.c.bucket, func.count().label("plays"), func.sum(p.c.ms).label("ms"))
        .group_by(p.c.bucket)
        .subquery("agg")
    )
    first = func.date_trunc(scale, bindparam("lstart", to_local(w.start, w.tz), DateTime))
    last = func.date_trunc(scale, bindparam("lend", to_local(w.end - ONE_US, w.tz), DateTime))
    buckets = (
        func.generate_series(first, last, cast(literal(f"1 {scale}", String), Interval))
        .table_valued("b", name="buckets")
        .render_derived()
    )
    series = buckets.c.b
    q = (
        select(series, func.coalesce(agg.c.plays, 0), func.coalesce(agg.c.ms, 0))
        .select_from(buckets)
        .outerjoin(agg, agg.c.bucket == series)
        .order_by(series)
    )
    rows = await session.execute(q)
    return Timeline(
        scale=scale,
        points=[TimelinePoint(start=b, plays=n, minutes=minutes(ms)) for b, n, ms in rows],
    )


# -- top lists --------------------------------------------------------------------------------


def _ranked(w: Window, key, *extra_order, limit: int, offset: int) -> Select:
    plays = func.count().label("plays")
    ms = func.sum(Song.duration_ms).label("ms")
    return (
        _plays(key, plays, ms, w=w)
        .group_by(key)
        .order_by(desc(ms), desc(plays), *extra_order, key)
        .limit(limit)
        .offset(offset)
    )


async def top_tracks(
    session: AsyncSession, w: Window, catalog: Catalog | None, *, limit: int = 10, offset: int = 0
) -> list[RankedTrack]:
    rows = (await session.execute(_ranked(w, Play.songid, limit=limit, offset=offset))).all()
    refs = await track_refs(session, catalog, [r[0] for r in rows])
    return [
        RankedTrack(rank=offset + i + 1, track=refs[sid], plays=n, minutes=minutes(ms))
        for i, (sid, n, ms) in enumerate(rows)
    ]


async def top_artists(
    session: AsyncSession, w: Window, catalog: Catalog | None, *, limit: int = 10, offset: int = 0
) -> list[RankedArtist]:
    rows = (await session.execute(_ranked(w, Song.artistid, limit=limit, offset=offset))).all()
    refs = await artist_refs(session, catalog, [r[0] for r in rows])
    return [
        RankedArtist(rank=offset + i + 1, artist=refs[aid], plays=n, minutes=minutes(ms))
        for i, (aid, n, ms) in enumerate(rows)
    ]


async def top_albums(
    session: AsyncSession, w: Window, catalog: Catalog | None, *, limit: int = 10, offset: int = 0
) -> list[RankedAlbum]:
    rows = (await session.execute(_ranked(w, Song.albumid, limit=limit, offset=offset))).all()
    refs = await album_refs(session, catalog, [r[0] for r in rows])
    return [
        RankedAlbum(rank=offset + i + 1, album=refs[aid], plays=n, minutes=minutes(ms))
        for i, (aid, n, ms) in enumerate(rows)
    ]


async def top_genres(
    session: AsyncSession, w: Window, *, limit: int = 10, offset: int = 0
) -> list[RankedGenre]:
    """A play counts towards every genre of its artist; ``share`` is relative to all minutes in
    the window (so shares can add up to more than 1 when artists have several genres)."""
    total_ms = _plays(_TOTAL_MS, w=w).scalar_subquery()
    plays = func.count().label("plays")
    ms = func.sum(Song.duration_ms).label("ms")
    q = (
        _plays(Genre.name, plays, ms, total_ms, w=w)
        .join(ArtistGenre, ArtistGenre.artistid == Song.artistid)
        .join(Genre, Genre.gid == ArtistGenre.gid)
        .group_by(Genre.name)
        .order_by(desc(ms), desc(plays), Genre.name)
        .limit(limit)
        .offset(offset)
    )
    rows = (await session.execute(q)).all()
    return [
        RankedGenre(
            rank=offset + i + 1, genre=g, plays=n, minutes=minutes(m), share=ratio(m, total)
        )
        for i, (g, n, m, total) in enumerate(rows)
    ]


# -- recent -----------------------------------------------------------------------------------


async def recent(
    session: AsyncSession,
    userid: int,
    catalog: Catalog | None,
    *,
    limit: int = 20,
    before: datetime | None = None,
) -> list[RecentPlay]:
    q = select(Play.time, Play.songid).where(Play.userid == userid)
    if before is not None:
        q = q.where(Play.time < before)
    rows = (await session.execute(q.order_by(desc(Play.time)).limit(limit))).all()
    refs = await track_refs(session, catalog, [r.songid for r in rows])
    return [RecentPlay(played_at=r.time, track=refs[r.songid]) for r in rows]


# -- rhythm -----------------------------------------------------------------------------------


def persona_for_hour(hour: int) -> Persona:
    if 5 <= hour < 11:
        return "early_bird"
    if 11 <= hour < 17:
        return "daytime"
    if 17 <= hour < 22:
        return "evening"
    return "night_owl"


def _argmax(values: Sequence[float]) -> int | None:
    best = max(values, default=0)
    return values.index(best) if best > 0 else None


async def rhythm(session: AsyncSession, w: Window) -> Rhythm:
    """7x24 heatmap of minutes (weekday 0 = Monday) in local time. The persona follows the peak
    hour: early_bird 5-11h, daytime 11-17h, evening 17-22h, night_owl 22-5h."""
    p = plays_sub(w)
    rows = await session.execute(
        select(p.c.dow, p.c.hour, func.sum(p.c.ms)).group_by(p.c.dow, p.c.hour)
    )
    heat = [[0.0] * 24 for _ in range(7)]
    raw = [[0] * 24 for _ in range(7)]
    for dow, hour, ms in rows:
        raw[dow][hour] = ms
        heat[dow][hour] = minutes(ms)
    by_hour = [minutes(sum(raw[d][h] for d in range(7))) for h in range(24)]
    by_weekday = [minutes(sum(raw[d])) for d in range(7)]
    peak_hour = _argmax(by_hour)
    return Rhythm(
        heatmap=heat,
        by_hour=by_hour,
        by_weekday=by_weekday,
        peak_hour=peak_hour,
        peak_weekday=_argmax(by_weekday),
        persona=persona_for_hour(peak_hour) if peak_hour is not None else None,
        tz=w.tz,
    )


# -- calendar / days --------------------------------------------------------------------------


async def daily(session: AsyncSession, w: Window) -> list[CalendarDay]:
    p = plays_sub(w)
    rows = await session.execute(
        select(p.c.day, func.count(), func.sum(p.c.ms)).group_by(p.c.day).order_by(p.c.day)
    )
    return [CalendarDay(date=d, plays=n, minutes=minutes(ms)) for d, n, ms in rows]


async def calendar(session: AsyncSession, userid: int | None, year: int, tz: str) -> Calendar:
    start, end = year_bounds(year, tz)
    days = await daily(session, Window(start, end, userid, tz))
    return Calendar(
        year=year,
        days=days,
        max_minutes=max((d.minutes for d in days), default=0.0),
        total_minutes=round(sum(d.minutes for d in days), 2),
    )


async def peak_day(session: AsyncSession, w: Window) -> tuple[date, int, float, int | None] | None:
    """``(day, plays, minutes, top songid)`` for the local day with the most minutes."""
    p = plays_sub(w)
    ms = func.sum(p.c.ms)
    row = (
        await session.execute(
            select(p.c.day, func.count(), ms).group_by(p.c.day).order_by(desc(ms), p.c.day).limit(1)
        )
    ).first()
    if row is None:
        return None
    day, n, total = row
    songs = await session.execute(
        select(p.c.songid)
        .where(p.c.day == day)
        .group_by(p.c.songid)
        .order_by(desc(func.count()), desc(func.sum(p.c.ms)), p.c.songid)
        .limit(1)
    )
    return day, n, minutes(total), songs.scalar_one_or_none()


# -- streaks ----------------------------------------------------------------------------------


async def streak_islands(session: AsyncSession, w: Window) -> list[DateRange]:
    """Runs of consecutive local days with at least one play (gaps-and-islands), oldest first."""
    p = plays_sub(w)
    d = select(p.c.day).distinct().subquery("d")
    grp = (d.c.day - cast(func.row_number().over(order_by=d.c.day), Integer)).label("grp")
    g = select(d.c.day, grp).subquery("g")
    rows = await session.execute(
        select(func.min(g.c.day), func.max(g.c.day), func.count())
        .group_by(g.c.grp)
        .order_by(func.min(g.c.day))
    )
    return [DateRange(start=s, end=e, length=n) for s, e, n in rows]


def longest(islands: Sequence[DateRange]) -> DateRange | None:
    """Longest run; ties go to the most recent one."""
    best: DateRange | None = None
    for isl in islands:
        if best is None or isl.length >= best.length:
            best = isl
    return best


async def streaks(
    session: AsyncSession, userid: int, tz: str, *, today: date | None = None
) -> Streaks:
    """All-time streaks. The current streak counts while its last day is today or yesterday."""
    today = today or local_today(tz)
    islands = await streak_islands(
        session, Window(datetime(1970, 1, 1), datetime(9999, 1, 1), userid, tz)
    )
    last = islands[-1] if islands else None
    current = last if last is not None and (today - last.end).days <= 1 else None
    return Streaks(current=current, longest=longest(islands))


def active_day_count(islands: Sequence[DateRange]) -> int:
    return sum(i.length for i in islands)


# -- repeats ----------------------------------------------------------------------------------


async def repeat_rows(session: AsyncSession, w: Window, *, limit: int) -> list[tuple]:
    p = plays_sub(w)
    n = func.count().label("n")
    rows = await session.execute(
        select(p.c.songid, p.c.day, n)
        .group_by(p.c.songid, p.c.day)
        .having(func.count() > 1)
        .order_by(desc(n), desc(p.c.day), p.c.songid)
        .limit(limit)
    )
    return [tuple(r) for r in rows]


async def repeats(
    session: AsyncSession, w: Window, catalog: Catalog | None, *, limit: int = 10
) -> list[RepeatDay]:
    """Most plays of a single track within one local day (only days with 2+ plays)."""
    rows = await repeat_rows(session, w, limit=limit)
    refs = await track_refs(session, catalog, [r[0] for r in rows])
    return [RepeatDay(track=refs[sid], date=day, plays=n) for sid, day, n in rows]


# -- artist detail ----------------------------------------------------------------------------


async def artist_ids_for(session: AsyncSession, spotify_artist_id: str) -> list[int]:
    """DB ids for a Spotify artist id (the legacy schema doesn't enforce unique uris)."""
    rows = await session.execute(
        select(Artist.artistid)
        .where(Artist.uri == f"spotify:artist:{spotify_artist_id}")
        .order_by(Artist.artistid)
    )
    return list(rows.scalars())


async def listener_standing(
    session: AsyncSession, w: Window, artist_ids: Sequence[int], userid: int
) -> tuple[int | None, int]:
    """``(your rank among public listeners, number of public listeners)`` for the artist."""
    ms = func.sum(Song.duration_ms).label("ms")
    per_user = (
        select(Play.userid, ms, User.allow_public_display.label("public"))
        .join(Song, Song.songid == Play.songid)
        .join(User, User.userid == Play.userid)
        .where(Play.time >= w.start, Play.time < w.end, Song.artistid.in_(artist_ids))
        .where((User.allow_public_display.is_(True)) | (Play.userid == userid))
        .group_by(Play.userid, User.allow_public_display)
    )
    rows = (await session.execute(per_user)).all()
    listeners = sum(1 for r in rows if r.public)
    mine = next((r.ms for r in rows if r.userid == userid), None)
    if mine is None:
        return None, listeners
    ahead = sum(1 for r in rows if r.public and r.userid != userid and r.ms > mine)
    return ahead + 1, listeners


async def artist_detail(
    session: AsyncSession, w: Window, spotify_artist_id: str, catalog: Catalog | None
) -> ArtistDetail | None:
    """Stats for one artist in the window; ``None`` if the artist isn't in the database."""
    ids = await artist_ids_for(session, spotify_artist_id)
    if not ids or w.userid is None:
        return None
    aw = replace(w, artist_ids=tuple(ids))

    # rank among the user's artists in the window + share of the user's minutes
    ms = func.sum(Song.duration_ms)
    per_artist = (
        _plays(
            Song.artistid,
            func.count().label("plays"),
            ms.label("ms"),
            func.rank().over(order_by=(desc(ms), desc(func.count()))).label("rank"),
            func.sum(ms).over().label("total"),
            w=w,
        )
        .group_by(Song.artistid)
        .subquery()
    )
    row = (
        await session.execute(
            select(per_artist).where(per_artist.c.artistid.in_(ids)).order_by(per_artist.c.rank)
        )
    ).all()
    plays_n = sum(r.plays for r in row)
    ms_total = sum(r.ms for r in row)
    user_total = row[0].total if row else 0

    first, last = (
        await session.execute(
            select(func.min(Play.time), func.max(Play.time))
            .join(Song, Song.songid == Play.songid)
            .where(Play.userid == w.userid, Song.artistid.in_(ids))
        )
    ).one()
    listener_rank, listeners = await listener_standing(session, w, ids, w.userid)
    refs = await artist_refs(session, catalog, ids[:1])
    return ArtistDetail(
        artist=refs[ids[0]],
        plays=plays_n,
        minutes=minutes(ms_total),
        first_played=first,
        last_played=last,
        rank=row[0].rank if row else None,
        share=ratio(ms_total, user_total),
        timeline=(await timeline(session, aw, "month")).points,
        top_tracks=await top_tracks(session, aw, catalog, limit=10),
        listener_rank=listener_rank,
        listeners=listeners,
    )
