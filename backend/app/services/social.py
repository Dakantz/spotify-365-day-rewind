"""Community features: leaderboard, user search, public profiles and taste comparison.

Privacy rule: other users are only ever visible when they opted in (``allow_public_display``);
you can always see yourself.
"""

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import timedelta

from sqlalchemy import desc, distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Play, Song, User
from app.schemas.common import PublicUser, RankedTrack
from app.schemas.social import Comparison, LeaderboardEntry, PublicProfile, SharedArtist
from app.services import stats
from app.services.enrich import artist_refs, track_refs
from app.services.stats import Window
from app.services.timeutil import utcnow
from app.spotify.catalog import Catalog


async def public_users(catalog: Catalog | None, users: Iterable[User]) -> dict[int, PublicUser]:
    """``{userid: PublicUser}``; profile pictures come from the catalog cache (set at login)."""
    users = list(users)
    art = await catalog.lookup([u.uri for u in users], fetch=False) if catalog else {}
    return {
        u.userid: PublicUser(
            id=u.spotify_id, name=u.name, image_url=(art.get(u.uri) or {}).get("image_url")
        )
        for u in users
    }


def can_view(viewer: User, other: User) -> bool:
    return other.allow_public_display or other.userid == viewer.userid


async def visible_user(session: AsyncSession, viewer: User, spotify_id: str) -> User | None:
    """The user with this Spotify id if ``viewer`` may see them, else ``None``."""
    rows = await session.execute(
        select(User).where(User.uri == f"spotify:user:{spotify_id}").order_by(User.userid)
    )
    for user in rows.scalars():
        if can_view(viewer, user):
            return user
    return None


# -- leaderboard ------------------------------------------------------------------------------


async def leaderboard(
    session: AsyncSession,
    w: Window,
    me: User,
    catalog: Catalog | None,
    *,
    artist_id: str | None = None,
    limit: int = 10,
) -> list[LeaderboardEntry]:
    """Public users ranked by minutes (then plays) in the window, optionally for one artist
    (``artist_id`` = Spotify artist id)."""
    w = replace(w, userid=None)
    if artist_id is not None:
        ids = await stats.artist_ids_for(session, artist_id)
        if not ids:
            return []
        w = replace(w, artist_ids=tuple(ids))
    plays = func.count().label("plays")
    ms = func.sum(Song.duration_ms).label("ms")
    q = (
        select(User, plays, ms)
        .select_from(Play)
        .join(Song, Song.songid == Play.songid)
        .join(User, User.userid == Play.userid)
        .where(*stats.window_filter(w), User.allow_public_display.is_(True))
        .group_by(User.userid)
        .order_by(desc(ms), desc(plays), User.userid)
        .limit(limit)
    )
    rows = (await session.execute(q)).all()
    pub = await public_users(catalog, [r[0] for r in rows])
    return [
        LeaderboardEntry(
            rank=i + 1,
            user=pub[u.userid],
            plays=n,
            minutes=stats.minutes(m),
            is_me=u.userid == me.userid,
        )
        for i, (u, n, m) in enumerate(rows)
    ]


# -- users ------------------------------------------------------------------------------------


def like_escape(q: str) -> str:
    return q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def search_users(
    session: AsyncSession, q: str, catalog: Catalog | None, *, limit: int = 20
) -> list[PublicUser]:
    """Public users whose name contains ``q`` (case-insensitive); prefix matches first."""
    needle = like_escape(q.strip())
    if not needle:
        return []
    rows = await session.execute(
        select(User)
        .where(User.allow_public_display.is_(True))
        .where(User.name.ilike(f"%{needle}%", escape="\\"))
        .order_by(desc(User.name.ilike(f"{needle}%", escape="\\")), func.lower(User.name))
        .limit(limit)
    )
    users = list(rows.scalars())
    pub = await public_users(catalog, users)
    return [pub[u.userid] for u in users]


async def profile(
    session: AsyncSession, user: User, w: Window, catalog: Catalog | None, *, limit: int = 10
) -> PublicProfile:
    w = replace(w, userid=user.userid)
    now = utcnow()
    last30 = await stats.totals(session, Window(now - timedelta(days=30), now, user.userid))
    return PublicProfile(
        user=(await public_users(catalog, [user]))[user.userid],
        top_artists=await stats.top_artists(session, w, catalog, limit=limit),
        top_tracks=await stats.top_tracks(session, w, catalog, limit=limit),
        recent=await stats.recent(session, user.userid, catalog, limit=limit),
        minutes_30d=last30.minutes,
    )


# -- compare ----------------------------------------------------------------------------------


def taste_match(a: Mapping[int, float], b: Mapping[int, float]) -> int:
    """Taste match 0..100: cosine similarity of the two users' artist vectors, where each
    component is ``sqrt(minutes listened to that artist)``. The square root damps a single
    dominant artist so the breadth of overlap matters too. Identical listening -> 100,
    no artist in common -> 0."""
    if not a or not b:
        return 0
    va = {k: math.sqrt(v) for k, v in a.items()}
    vb = {k: math.sqrt(v) for k, v in b.items()}
    dot = sum(va[k] * vb[k] for k in va.keys() & vb.keys())
    norm = math.sqrt(sum(x * x for x in va.values())) * math.sqrt(sum(x * x for x in vb.values()))
    return max(0, min(100, round(100 * dot / norm))) if norm else 0


async def _artist_minutes(
    session: AsyncSession, w: Window, userids: Sequence[int]
) -> dict[int, dict[int, float]]:
    rows = await session.execute(
        select(Play.userid, Song.artistid, func.sum(Song.duration_ms))
        .join(Song, Song.songid == Play.songid)
        .where(Play.time >= w.start, Play.time < w.end, Play.userid.in_(userids))
        .group_by(Play.userid, Song.artistid)
    )
    out: dict[int, dict[int, float]] = {u: {} for u in userids}
    for uid, aid, ms in rows:
        out[uid][aid] = ms / stats.MS_PER_MINUTE
    return out


async def _shared_tracks(
    session: AsyncSession, w: Window, userids: Sequence[int], catalog: Catalog | None, limit: int
) -> list[RankedTrack]:
    ms = func.sum(Song.duration_ms).label("ms")
    plays = func.count().label("plays")
    rows = (
        await session.execute(
            select(Play.songid, plays, ms)
            .join(Song, Song.songid == Play.songid)
            .where(Play.time >= w.start, Play.time < w.end, Play.userid.in_(userids))
            .group_by(Play.songid)
            .having(func.count(distinct(Play.userid)) == len(set(userids)))
            .order_by(desc(ms), desc(plays), Play.songid)
            .limit(limit)
        )
    ).all()
    refs = await track_refs(session, catalog, [r.songid for r in rows])
    return [
        RankedTrack(rank=i + 1, track=refs[sid], plays=n, minutes=stats.minutes(m))
        for i, (sid, n, m) in enumerate(rows)
    ]


async def compare(
    session: AsyncSession,
    me: User,
    other: User,
    w: Window,
    catalog: Catalog | None,
    *,
    limit: int = 10,
    only_limit: int = 5,
) -> Comparison:
    vectors = await _artist_minutes(session, w, [me.userid, other.userid])
    mine, theirs = vectors[me.userid], vectors[other.userid]
    shared = sorted(mine.keys() & theirs.keys(), key=lambda a: (-(mine[a] + theirs[a]), a))[:limit]
    only_me = sorted(mine.keys() - theirs.keys(), key=lambda a: (-mine[a], a))[:only_limit]
    only_them = sorted(theirs.keys() - mine.keys(), key=lambda a: (-theirs[a], a))[:only_limit]
    refs = await artist_refs(session, catalog, [*shared, *only_me, *only_them])
    users = await public_users(catalog, [me, other])
    return Comparison(
        me=users[me.userid],
        other=users[other.userid],
        match=taste_match(mine, theirs),
        shared_artists=[
            SharedArtist(
                artist=refs[a], my_minutes=round(mine[a], 2), their_minutes=round(theirs[a], 2)
            )
            for a in shared
        ],
        shared_tracks=await _shared_tracks(session, w, [me.userid, other.userid], catalog, limit),
        only_me=[refs[a] for a in only_me],
        only_them=[refs[a] for a in only_them],
    )
