"""Generated playlists: list, preview, create, queue a refresh, stop auto-refresh."""

from typing import Annotated

from arq.connections import ArqRedis
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import CatalogDep, CurrentUser, HttpDep, SessionDep, SpotifyDep
from app.api.errors import errors
from app.core.redis import get_redis
from app.jobs import names
from app.jobs.enqueue import queue_audio_analysis
from app.models import Playlist
from app.schemas.common import Message, TrackRef
from app.schemas.playlist import PlaylistOut, PlaylistParams
from app.services.playlists import PlaylistService, playlist_out, user_playlists

router = APIRouter()

QueueDep = Annotated[ArqRedis, Depends(get_redis)]


async def _own_playlist(session: SessionDep, user: CurrentUser, playlist_id: int) -> Playlist:
    row = await session.get(Playlist, playlist_id)
    if row is None or row.userid != user.userid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Playlist not found")
    return row


OwnPlaylist = Annotated[Playlist, Depends(_own_playlist)]


def _service(
    session: SessionDep,
    user: CurrentUser,
    spotify: SpotifyDep,
    catalog: CatalogDep,
    http: HttpDep,
) -> PlaylistService:
    return PlaylistService(session, user, spotify, catalog=catalog, http=http)


ServiceDep = Annotated[PlaylistService, Depends(_service)]


@router.get("", response_model=list[PlaylistOut])
async def list_playlists(session: SessionDep, user: CurrentUser) -> list[PlaylistOut]:
    return await user_playlists(session, user.userid)


@router.post("/preview", response_model=list[TrackRef])
async def preview_playlist(
    params: PlaylistParams, service: ServiceDep, queue: QueueDep
) -> list[TrackRef]:
    tracks = await service.preview(params)
    await queue_audio_analysis(queue, service.missing_features)
    return tracks


@router.post("", response_model=PlaylistOut)
async def create_playlist(
    params: PlaylistParams, service: ServiceDep, queue: QueueDep
) -> PlaylistOut:
    row = await service.create(params)
    await queue_audio_analysis(queue, service.missing_features)
    out = playlist_out(row)
    assert out is not None
    return out


@router.post("/{playlist_id}/refresh", response_model=Message, responses=errors(404, 409))
async def refresh_playlist(playlist: OwnPlaylist, queue: QueueDep) -> Message:
    if not playlist.active:
        raise HTTPException(status.HTTP_409_CONFLICT, "Playlist is no longer auto-refreshed")
    pid = playlist.playlistid
    await queue.enqueue_job(names.REFRESH_PLAYLIST, pid, _job_id=f"playlist:{pid}")
    return Message(message="Playlist refresh queued")


@router.delete("/{playlist_id}", response_model=Message, responses=errors(404))
async def deactivate_playlist(playlist: OwnPlaylist, session: SessionDep) -> Message:
    playlist.active = False
    await session.commit()
    return Message(message="Playlist will no longer be refreshed")
