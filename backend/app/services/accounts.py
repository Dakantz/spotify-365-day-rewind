"""Login via Spotify OAuth, the user's own account settings and background-job requests."""

import secrets
from typing import Any

import httpx
from arq.connections import ArqRedis
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_token
from app.jobs import names
from app.models import Play, User
from app.schemas.common import TrackRef
from app.schemas.stats import NowPlaying
from app.schemas.user import AuthResponse, LoginUrl, Me, MeUpdate
from app.spotify import SpotifyAuth, SpotifyClient, SpotifyError, id_from_uri
from app.spotify.catalog import Catalog, _best_image

STATE_TTL_SECONDS = 600


class LoginError(Exception):
    """The authorization code could not be exchanged / the profile could not be read."""


def _state_key(state: str) -> str:
    return f"oauth_state:{state}"


async def login_url(redis: Redis, redirect_uri: str) -> LoginUrl:
    """Spotify authorize URL. The random ``state`` is kept in Redis for 10 minutes; the frontend
    compares it with the ``state`` Spotify sends back (CSRF protection)."""
    state = secrets.token_urlsafe(24)
    await redis.set(_state_key(state), redirect_uri, ex=STATE_TTL_SECONDS)
    return LoginUrl(url=SpotifyAuth().authorize_url(redirect_uri, state), state=state)


async def callback(
    session: AsyncSession, redis: ArqRedis, http: httpx.AsyncClient, code: str, redirect_uri: str
) -> AuthResponse:
    """Exchange the code, create/update the user (by Spotify uri), queue the initial import."""
    try:
        tokens = await SpotifyAuth(http).exchange_code(code, redirect_uri)
        profile = await SpotifyClient(tokens["access_token"], http=http).me()
    except (SpotifyError, httpx.HTTPError, KeyError) as e:
        raise LoginError(str(e)) from e

    uri = profile.get("uri") or f"spotify:user:{profile['id']}"
    user = (
        await session.execute(select(User).where(User.uri == uri).order_by(User.userid).limit(1))
    ).scalar_one_or_none()
    if user is None:
        user = User(uri=uri, refreshtoken="")
        session.add(user)
    user.token = tokens["access_token"]
    user.refreshtoken = tokens.get("refresh_token") or user.refreshtoken
    user.redirecturl = redirect_uri
    user.name = profile.get("display_name") or profile.get("id") or uri
    user.email = profile.get("email") or user.email or ""
    await session.commit()

    image = _best_image(profile.get("images"))
    if image:
        await Catalog(redis).remember(uri, {"image_url": image})
    await redis.enqueue_job(names.INIT_USER, user.userid, _job_id=f"init:{user.userid}")
    return AuthResponse(token=create_token(user.userid), user=await me(session, redis, user))


async def me(session: AsyncSession, redis: Redis, user: User) -> Me:
    first, total = (
        await session.execute(
            select(func.min(Play.time), func.count()).where(Play.userid == user.userid)
        )
    ).one()
    art = await Catalog(redis).lookup([user.uri], fetch=False)
    return Me(
        id=user.spotify_id,
        name=user.name,
        email=user.email,
        image_url=(art.get(user.uri) or {}).get("image_url"),
        report_weekly=user.report_weekly,
        report_monthly=user.report_monthly,
        allow_public_display=user.allow_public_display,
        first_play=first,
        total_plays=total,
    )


async def update_me(session: AsyncSession, redis: Redis, user: User, update: MeUpdate) -> Me:
    for field, value in update.model_dump(exclude_none=True).items():
        setattr(user, field, value)
    await session.commit()
    return await me(session, redis, user)


async def request_export(redis: ArqRedis, user: User) -> None:
    await redis.enqueue_job(names.EXPORT_USER, user.userid)


async def request_deletion(redis: ArqRedis, user: User) -> None:
    await redis.enqueue_job(names.DELETE_USER, user.userid)


def track_ref_from_spotify(track: dict[str, Any]) -> TrackRef:
    artist = (track.get("artists") or [{}])[0]
    album = track.get("album") or {}
    return TrackRef(
        id=track.get("id") or id_from_uri(track["uri"]),
        uri=track["uri"],
        name=track.get("name", ""),
        artist_id=artist.get("id", ""),
        artist_name=artist.get("name", ""),
        album_id=album.get("id", ""),
        album_name=album.get("name", ""),
        image_url=_best_image(album.get("images")),
        duration_ms=track.get("duration_ms") or 0,
        explicit=bool(track.get("explicit")),
    )


async def now_playing(spotify: SpotifyClient, catalog: Catalog) -> NowPlaying:
    """What the user is listening to right now. Nothing playing (204), a podcast/ad, or a
    Spotify error all yield ``is_playing=false`` rather than an error."""
    try:
        data = await spotify.currently_playing()
    except (SpotifyError, httpx.HTTPError):
        return NowPlaying(is_playing=False)
    item = (data or {}).get("item")
    if not data or not item or item.get("type", "track") != "track" or not item.get("uri"):
        return NowPlaying(is_playing=False)
    await catalog.remember_track(item)
    return NowPlaying(
        is_playing=bool(data.get("is_playing")),
        track=track_ref_from_spotify(item),
        progress_ms=data.get("progress_ms"),
    )
