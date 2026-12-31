"""Turn database rows into API references, adding artwork from the catalog cache."""

from collections.abc import Iterable, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Artist, Song
from app.schemas.common import AlbumRef, ArtistRef, TrackRef
from app.spotify.catalog import Catalog
from app.spotify.client import id_from_uri


async def load_songs(session: AsyncSession, songids: Iterable[int]) -> dict[int, Song]:
    ids = list(set(songids))
    if not ids:
        return {}
    rows = await session.execute(
        select(Song)
        .where(Song.songid.in_(ids))
        .options(selectinload(Song.artist), selectinload(Song.album))
    )
    return {s.songid: s for s in rows.scalars()}


async def load_artists(session: AsyncSession, artistids: Iterable[int]) -> dict[int, Artist]:
    ids = list(set(artistids))
    if not ids:
        return {}
    rows = await session.execute(
        select(Artist).where(Artist.artistid.in_(ids)).options(selectinload(Artist.genres))
    )
    return {a.artistid: a for a in rows.scalars()}


def track_ref(song: Song, image_url: str | None = None) -> TrackRef:
    return TrackRef(
        id=id_from_uri(song.uri),
        uri=song.uri,
        name=song.name,
        artist_id=id_from_uri(song.artist.uri),
        artist_name=song.artist.name,
        album_id=id_from_uri(song.album.uri),
        album_name=song.album.name,
        image_url=image_url,
        duration_ms=song.duration_ms,
        explicit=song.explicit,
    )


def artist_ref(artist: Artist, image_url: str | None = None) -> ArtistRef:
    return ArtistRef(
        id=id_from_uri(artist.uri),
        uri=artist.uri,
        name=artist.name,
        image_url=image_url,
        genres=[g.name for g in artist.genres],
    )


async def track_refs(
    session: AsyncSession, catalog: Catalog | None, songids: Sequence[int]
) -> dict[int, TrackRef]:
    """``{songid: TrackRef}``; artwork via the track's album uri (cheap cache hits)."""
    songs = await load_songs(session, songids)
    art = await catalog.lookup([s.album.uri for s in songs.values()]) if catalog else {}
    missing = [s.uri for s in songs.values() if s.album.uri not in art]
    track_art = await catalog.lookup(missing) if catalog and missing else {}
    out = {}
    for sid, song in songs.items():
        info = art.get(song.album.uri) or track_art.get(song.uri) or {}
        out[sid] = track_ref(song, info.get("image_url"))
    return out


async def artist_refs(
    session: AsyncSession, catalog: Catalog | None, artistids: Sequence[int]
) -> dict[int, ArtistRef]:
    artists = await load_artists(session, artistids)
    art = await catalog.lookup([a.uri for a in artists.values()]) if catalog else {}
    return {
        aid: artist_ref(a, (art.get(a.uri) or {}).get("image_url")) for aid, a in artists.items()
    }


async def album_refs(
    session: AsyncSession, catalog: Catalog | None, albumids: Sequence[int]
) -> dict[int, AlbumRef]:
    from app.models import Album

    ids = list(set(albumids))
    if not ids:
        return {}
    rows = await session.execute(
        select(Album).where(Album.albumid.in_(ids)).options(selectinload(Album.artist))
    )
    albums = {a.albumid: a for a in rows.scalars()}
    art = await catalog.lookup([a.uri for a in albums.values()]) if catalog else {}
    return {
        aid: AlbumRef(
            id=id_from_uri(a.uri),
            uri=a.uri,
            name=a.name,
            artist_name=a.artist.name,
            image_url=(art.get(a.uri) or {}).get("image_url"),
        )
        for aid, a in albums.items()
    }
