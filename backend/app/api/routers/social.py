"""``/api/leaderboard``, ``/api/users/*``, ``/api/compare/*`` — public users only."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentUser, PeriodDep, SessionDep
from app.api.errors import errors
from app.api.params import ArtworkDep, Limit
from app.models import User
from app.schemas.common import PublicUser
from app.schemas.social import Comparison, LeaderboardEntry, PublicProfile
from app.services import social
from app.services.stats import Window

router = APIRouter()


async def _visible(session: SessionDep, viewer: User, spotify_id: str) -> User:
    other = await social.visible_user(session, viewer, spotify_id)
    if other is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return other


@router.get("/leaderboard")
async def leaderboard(
    session: SessionDep,
    user: CurrentUser,
    period: PeriodDep,
    catalog: ArtworkDep,
    artist_id: Annotated[str | None, Query(description="Spotify artist id")] = None,
    limit: Limit = 10,
) -> list[LeaderboardEntry]:
    w = Window(period.start, period.end)
    return await social.leaderboard(session, w, user, catalog, artist_id=artist_id, limit=limit)


@router.get("/users/search")
async def search_users(
    session: SessionDep,
    user: CurrentUser,
    catalog: ArtworkDep,
    q: Annotated[str, Query(min_length=1, max_length=100)],
    limit: Limit = 20,
) -> list[PublicUser]:
    return await social.search_users(session, q, catalog, limit=limit)


@router.get("/users/{spotify_id}", responses=errors(404))
async def user_profile(
    spotify_id: str,
    session: SessionDep,
    user: CurrentUser,
    period: PeriodDep,
    catalog: ArtworkDep,
) -> PublicProfile:
    other = await _visible(session, user, spotify_id)
    return await social.profile(session, other, Window(period.start, period.end), catalog)


@router.get("/compare/{spotify_id}", responses=errors(404))
async def compare_users(
    spotify_id: str,
    session: SessionDep,
    user: CurrentUser,
    period: PeriodDep,
    catalog: ArtworkDep,
) -> Comparison:
    other = await _visible(session, user, spotify_id)
    return await social.compare(session, user, other, Window(period.start, period.end), catalog)
