"""Build a SpotifyClient for a stored user that transparently refreshes expired tokens."""

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.spotify import SpotifyAuth, SpotifyClient


async def refresh_user_token(user: User, session: AsyncSession, http: httpx.AsyncClient) -> str:
    data = await SpotifyAuth(http).refresh(user.refreshtoken)
    user.token = data["access_token"]
    if data.get("refresh_token"):
        user.refreshtoken = data["refresh_token"]
    await session.commit()
    return user.token


def spotify_for_user(user: User, session: AsyncSession, http: httpx.AsyncClient) -> SpotifyClient:
    async def on_unauthorized() -> str:
        return await refresh_user_token(user, session, http)

    return SpotifyClient(user.token, http=http, on_unauthorized=on_unauthorized)
