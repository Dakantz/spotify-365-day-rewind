"""``/api/me/*`` — the logged-in user's account."""

from fastapi import APIRouter, Request

from app.api.deps import CurrentUser, RedisDep, SessionDep, SpotifyDep
from app.api.errors import VALIDATION_ERROR, errors
from app.api.params import ArtworkDep
from app.imports import uploads
from app.schemas.common import Message
from app.schemas.imports import ImportStatus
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
async def export_data(redis: RedisDep, user: CurrentUser) -> Message:
    await accounts.request_export(redis, user)
    return Message(message="Your export is being prepared and will be sent to your email.")


@router.delete("", status_code=202)
async def delete_me(redis: RedisDep, user: CurrentUser) -> Message:
    await accounts.request_deletion(redis, user)
    return Message(message="Your account and all listening data will be deleted shortly.")


@router.get("/now-playing")
async def now_playing(spotify: SpotifyDep, catalog: ArtworkDep) -> NowPlaying:
    return await accounts.now_playing(spotify, catalog)


# -- full-history import (Spotify privacy data export) -----------------------------------------
_UPLOAD_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["files"],
                    "properties": {
                        "files": {
                            "type": "array",
                            "items": {"type": "string", "format": "binary"},
                            "description": "The export .zip and/or its streaming history .json files",
                        }
                    },
                }
            }
        },
    }
}


@router.post(
    "/imports",
    status_code=202,
    openapi_extra=_UPLOAD_BODY,
    responses={**errors(409, 413, 415), **VALIDATION_ERROR},
)
async def create_import(request: Request, redis: RedisDep, user: CurrentUser) -> ImportStatus:
    """Upload Spotify's "Download your data" export (≤ 300 MB); imported in the background."""
    files = await uploads.read_files(request)
    return await uploads.start_import(redis, user, files)


@router.get("/imports")
async def list_imports(redis: RedisDep, user: CurrentUser) -> list[ImportStatus]:
    return await uploads.list_imports(redis, user)


@router.get("/imports/{import_id}", responses=errors(404))
async def get_import(import_id: str, redis: RedisDep, user: CurrentUser) -> ImportStatus:
    return await uploads.get_import(redis, user, import_id)
