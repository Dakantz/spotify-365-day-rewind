"""Helpers to seed listening data."""

import itertools
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Album, Artist, ArtistGenre, Genre, Play, Song, User

_seq = itertools.count(1)


class Factory:
    def __init__(self, session: AsyncSession) -> None:
        self.s = session

    async def user(self, name: str = "Alice", *, public: bool = False, **kw: object) -> User:
        n = next(_seq)
        user = User(
            name=name,
            email=f"{name.lower()}{n}@example.com",
            token=f"token-{n}",
            refreshtoken=f"refresh-{n}",
            redirecturl="http://localhost/callback",
            uri=f"spotify:user:{name.lower()}{n}",
            allow_public_display=public,
            **kw,
        )
        self.s.add(user)
        await self.s.commit()
        return user

    async def genre(self, name: str) -> Genre:
        g = Genre(name=name)
        self.s.add(g)
        await self.s.flush()
        return g

    async def artist(self, name: str = "Artist", genres: list[str] | None = None) -> Artist:
        n = next(_seq)
        artist = Artist(name=name, uri=f"spotify:artist:ar{n}")
        self.s.add(artist)
        await self.s.flush()
        for gname in genres or []:
            from sqlalchemy import select

            g = (
                await self.s.execute(select(Genre).where(Genre.name == gname))
            ).scalar_one_or_none()
            g = g or await self.genre(gname)
            self.s.add(ArtistGenre(artistid=artist.artistid, gid=g.gid))
        await self.s.commit()
        return artist

    async def song(
        self,
        name: str = "Song",
        artist: Artist | None = None,
        *,
        duration_ms: int = 180_000,
        explicit: bool = False,
    ) -> Song:
        n = next(_seq)
        artist = artist or await self.artist()
        album = Album(name=f"{name} (album)", uri=f"spotify:album:al{n}", artistid=artist.artistid)
        self.s.add(album)
        await self.s.flush()
        song = Song(
            name=name,
            uri=f"spotify:track:tr{n}",
            duration_ms=duration_ms,
            explicit=explicit,
            albumid=album.albumid,
            artistid=artist.artistid,
        )
        self.s.add(song)
        await self.s.commit()
        return song

    async def plays(self, user: User, song: Song, times: list[datetime]) -> None:
        for t in times:
            self.s.add(Play(userid=user.userid, songid=song.songid, time=t))
        await self.s.commit()
