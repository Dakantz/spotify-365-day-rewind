"""``/api/me/*`` — the logged-in user's account."""

from fastapi import APIRouter

from app.api.deps import CurrentUser, RedisDep, SessionDep, SpotifyDep
from app.api.params import ArtworkDep
from app.schemas.common import Message
from app.schemas.stats import NowPlaying
from app.schemas.user import Me, MeUpdate
from app.services import accounts

router = APIRouter()


@router.get("")
async def get_me(session: SessionDep, redis: RedisDep, user: CurrentUser) -> Me:
    return await accounts.me(session, redis, user)


@router.patch("")
async def update_me(body: MeUpdate, session: SessionDep, redis: RedisDep, user: CurrentUser) -> Me:
    return await accounts.update_me(session, redis, user, body)


@router.post("/export", status_code=202)
async def export(redis: RedisDep, user: CurrentUser) -> Message:
    await accounts.request_export(redis, user)
    return Message(message="Your export is being prepared and will be sent to your email.")


@router.delete("", status_code=202)
async def delete_me(redis: RedisDep, user: CurrentUser) -> Message:
    await accounts.request_deletion(redis, user)
    return Message(message="Your account and all listening data will be deleted shortly.")


@router.get("/now-playing")
async def now_playing(spotify: SpotifyDep, catalog: ArtworkDep) -> NowPlaying:
    return await accounts.now_playing(spotify, catalog)
