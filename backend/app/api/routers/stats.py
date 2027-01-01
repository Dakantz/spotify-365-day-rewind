"""``/api/stats/*`` — personal (``scope=me``) or community (``scope=global``) statistics."""

from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentUser, PeriodDep, ScopeDep, SessionDep
from app.api.errors import errors, invalid
from app.api.params import ArtworkDep, Limit, Offset, TzDep
from app.models import User
from app.schemas.common import (
    RankedAlbum,
    RankedArtist,
    RankedGenre,
    RankedTrack,
    RecentPlay,
    Scale,
    Scope,
)
from app.schemas.stats import (
    ArtistDetail,
    Calendar,
    Discoveries,
    RepeatDay,
    Rhythm,
    Streaks,
    Summary,
    Timeline,
)
from app.services import stats
from app.services.stats import Window
from app.services.timeutil import naive_utc, today

router = APIRouter()

MAX_POINTS = 5000
BUCKET = {
    "hour": timedelta(hours=1),
    "day": timedelta(days=1),
    "week": timedelta(weeks=1),
    "month": timedelta(days=28),
}


def window(period: PeriodDep, user: User, scope: Scope = "me", tz: str = "UTC") -> Window:
    return Window(period.start, period.end, user.userid if scope == "me" else None, tz)


@router.get("/summary")
async def summary(
    session: SessionDep, user: CurrentUser, period: PeriodDep, tz: TzDep, scope: ScopeDep = "me"
) -> Summary:
    return await stats.summary(session, window(period, user, scope, tz))


@router.get("/timeline")
async def timeline(
    session: SessionDep,
    user: CurrentUser,
    period: PeriodDep,
    tz: TzDep,
    scope: ScopeDep = "me",
    scale: Scale = "day",
) -> Timeline:
    """Zero-filled buckets; at most ``MAX_POINTS`` (pick a coarser ``scale`` for long ranges)."""
    if (period.end - period.start) / BUCKET[scale] > MAX_POINTS:
        raise invalid(
            "query", "scale", f"Too many {scale} buckets for this range; use a coarser scale"
        )
    return await stats.timeline(session, window(period, user, scope, tz), scale)


@router.get("/top/tracks")
async def top_tracks(
    session: SessionDep,
    user: CurrentUser,
    period: PeriodDep,
    catalog: ArtworkDep,
    scope: ScopeDep = "me",
    limit: Limit = 10,
    offset: Offset = 0,
) -> list[RankedTrack]:
    w = window(period, user, scope)
    return await stats.top_tracks(session, w, catalog, limit=limit, offset=offset)


@router.get("/top/artists")
async def top_artists(
    session: SessionDep,
    user: CurrentUser,
    period: PeriodDep,
    catalog: ArtworkDep,
    scope: ScopeDep = "me",
    limit: Limit = 10,
    offset: Offset = 0,
) -> list[RankedArtist]:
    w = window(period, user, scope)
    return await stats.top_artists(session, w, catalog, limit=limit, offset=offset)


@router.get("/top/albums")
async def top_albums(
    session: SessionDep,
    user: CurrentUser,
    period: PeriodDep,
    catalog: ArtworkDep,
    scope: ScopeDep = "me",
    limit: Limit = 10,
    offset: Offset = 0,
) -> list[RankedAlbum]:
    w = window(period, user, scope)
    return await stats.top_albums(session, w, catalog, limit=limit, offset=offset)


@router.get("/top/genres")
async def top_genres(
    session: SessionDep,
    user: CurrentUser,
    period: PeriodDep,
    scope: ScopeDep = "me",
    limit: Limit = 10,
    offset: Offset = 0,
) -> list[RankedGenre]:
    w = window(period, user, scope)
    return await stats.top_genres(session, w, limit=limit, offset=offset)


@router.get("/recent")
async def recent(
    session: SessionDep,
    user: CurrentUser,
    catalog: ArtworkDep,
    limit: Limit = 20,
    before: datetime | None = None,
) -> list[RecentPlay]:
    """Most recent plays first; page with ``before`` = ``played_at`` of the last item."""
    before = naive_utc(before) if before else None
    return await stats.recent(session, user.userid, catalog, limit=limit, before=before)


@router.get("/rhythm")
async def rhythm(
    session: SessionDep, user: CurrentUser, period: PeriodDep, tz: TzDep, scope: ScopeDep = "me"
) -> Rhythm:
    return await stats.rhythm(session, window(period, user, scope, tz))


@router.get("/calendar")
async def calendar(
    session: SessionDep,
    user: CurrentUser,
    tz: TzDep,
    year: int | None = Query(None, ge=2000, le=2100, description="default: current year"),
    scope: ScopeDep = "me",
) -> Calendar:
    year = year or today(tz).year
    return await stats.calendar(session, user.userid if scope == "me" else None, year, tz)


@router.get("/streaks")
async def streaks(session: SessionDep, user: CurrentUser, tz: TzDep) -> Streaks:
    return await stats.streaks(session, user.userid, tz)


@router.get("/discoveries")
async def discoveries(
    session: SessionDep,
    user: CurrentUser,
    period: PeriodDep,
    catalog: ArtworkDep,
    limit: Limit = 10,
) -> Discoveries:
    return await stats.discoveries(session, window(period, user), catalog, limit=limit)


@router.get("/repeats")
async def repeats(
    session: SessionDep,
    user: CurrentUser,
    period: PeriodDep,
    catalog: ArtworkDep,
    tz: TzDep,
    limit: Limit = 10,
) -> list[RepeatDay]:
    return await stats.repeats(session, window(period, user, "me", tz), catalog, limit=limit)


@router.get("/artists/{artist_id}", responses=errors(404))
async def artist_detail(
    artist_id: str,
    session: SessionDep,
    user: CurrentUser,
    period: PeriodDep,
    catalog: ArtworkDep,
    tz: TzDep,
) -> ArtistDetail:
    detail = await stats.artist_detail(session, window(period, user, "me", tz), artist_id, catalog)
    if detail is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Artist not found")
    return detail
