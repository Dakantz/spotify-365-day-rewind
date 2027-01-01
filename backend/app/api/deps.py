"""Shared FastAPI dependencies."""

from datetime import UTC, datetime, timedelta
from typing import Annotated

import httpx
from fastapi import Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import invalid
from app.core.db import get_session
from app.core.redis import get_redis
from app.core.security import decode_token
from app.models import User
from app.schemas.common import Scope
from app.services.spotify_session import spotify_for_user
from app.spotify import SpotifyClient
from app.spotify.catalog import Catalog

SessionDep = Annotated[AsyncSession, Depends(get_session)]
RedisDep = Annotated[Redis, Depends(get_redis)]

_bearer = HTTPBearer(auto_error=False)


async def get_optional_user(
    session: SessionDep,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User | None:
    if creds is None:
        return None
    user_id = decode_token(creds.credentials)
    if user_id is None:
        return None
    return await session.get(User, user_id)


async def get_current_user(user: Annotated[User | None, Depends(get_optional_user)]) -> User:
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def get_http(request: Request) -> httpx.AsyncClient:
    return request.app.state.http


HttpDep = Annotated[httpx.AsyncClient, Depends(get_http)]


async def get_spotify(user: CurrentUser, session: SessionDep, http: HttpDep) -> SpotifyClient:
    """Spotify client for the logged-in user; refreshes and persists the token on 401."""
    return spotify_for_user(user, session, http)


SpotifyDep = Annotated[SpotifyClient, Depends(get_spotify)]


async def get_catalog(redis: RedisDep, spotify: SpotifyDep) -> Catalog:
    return Catalog(redis, spotify)


CatalogDep = Annotated[Catalog, Depends(get_catalog)]


class Period:
    """``?from=&to=`` query params (ISO 8601). Defaults: last 28 days up to now.

    Values are converted to naive UTC, matching how plays.time is stored.
    """

    def __init__(
        self,
        from_: Annotated[datetime | None, Query(alias="from")] = None,
        to: Annotated[datetime | None, Query()] = None,
    ) -> None:
        end = _naive_utc(to) if to else datetime.now(UTC).replace(tzinfo=None)
        start = _naive_utc(from_) if from_ else end - timedelta(days=28)
        if start >= end:
            raise invalid("query", "from", "`from` must be before `to`")
        self.start, self.end = start, end


def _naive_utc(dt: datetime) -> datetime:
    return dt.astimezone(UTC).replace(tzinfo=None) if dt.tzinfo else dt


PeriodDep = Annotated[Period, Depends()]
ScopeDep = Annotated[Scope, Query()]
