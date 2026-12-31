"""Small ranking queries shared by the job-side services (playlists, reports, deletion mail).

These deliberately stay minimal; the richer statistics for the API live in ``app.services.stats``.
All times are naive UTC (as stored in ``plays.time``). ``userid=None`` means "everyone".
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Select, and_, desc, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models import Play, Song


@dataclass(frozen=True, slots=True)
class Ranked:
    id: int  # songid or artistid
    plays: int
    minutes: float


@dataclass(frozen=True, slots=True)
class Totals:
    plays: int
    minutes: float


def _window(q: Select, start: datetime | None, end: datetime | None, userid: int | None) -> Select:
    if start is not None:
        q = q.where(Play.time >= start)
    if end is not None:
        q = q.where(Play.time < end)
    if userid is not None:
        q = q.where(Play.userid == userid)
    return q


async def top_songs(
    session: AsyncSession,
    start: datetime | None,
    end: datetime | None,
    userid: int | None = None,
    *,
    limit: int = 50,
    offset: int = 0,
) -> list[Ranked]:
    plays = func.count().label("plays")
    q = (
        select(Play.songid, plays, func.sum(Song.duration_ms))
        .join(Song, Song.songid == Play.songid)
        .group_by(Play.songid)
        .order_by(desc(plays), Play.songid)
        .limit(limit)
        .offset(offset)
    )
    rows = await session.execute(_window(q, start, end, userid))
    return [Ranked(sid, n, (ms or 0) / 60000) for sid, n, ms in rows]


async def top_artists(
    session: AsyncSession,
    start: datetime | None,
    end: datetime | None,
    userid: int | None = None,
    *,
    limit: int = 50,
) -> list[Ranked]:
    plays = func.count().label("plays")
    q = (
        select(Song.artistid, plays, func.sum(Song.duration_ms))
        .select_from(Play)
        .join(Song, Song.songid == Play.songid)
        .group_by(Song.artistid)
        .order_by(desc(plays), Song.artistid)
        .limit(limit)
    )
    rows = await session.execute(_window(q, start, end, userid))
    return [Ranked(aid, n, (ms or 0) / 60000) for aid, n, ms in rows]


async def totals(
    session: AsyncSession,
    start: datetime | None = None,
    end: datetime | None = None,
    userid: int | None = None,
) -> Totals:
    q = (
        select(func.count(), func.coalesce(func.sum(Song.duration_ms), 0))
        .select_from(Play)
        .join(Song, Song.songid == Play.songid)
    )
    n, ms = (await session.execute(_window(q, start, end, userid))).one()
    return Totals(int(n), round(int(ms) / 60000, 1))


async def forgotten_songs(
    session: AsyncSession,
    cutoff: datetime,
    end: datetime,
    userid: int | None = None,
    *,
    min_plays: int = 2,
    limit: int = 30,
) -> list[Ranked]:
    """Songs played at least ``min_plays`` times before ``cutoff`` but not in [cutoff, end)."""
    recent = aliased(Play)
    recent_cond = [recent.songid == Play.songid, recent.time >= cutoff, recent.time < end]
    if userid is not None:
        recent_cond.append(recent.userid == userid)
    plays = func.count().label("plays")
    q = (
        select(Play.songid, plays, func.sum(Song.duration_ms))
        .join(Song, Song.songid == Play.songid)
        .where(~exists().where(and_(*recent_cond)))
        .group_by(Play.songid)
        .having(func.count() >= min_plays)
        .order_by(desc(plays), Play.songid)
        .limit(limit)
    )
    rows = await session.execute(_window(q, None, cutoff, userid))
    return [Ranked(sid, n, (ms or 0) / 60000) for sid, n, ms in rows]
