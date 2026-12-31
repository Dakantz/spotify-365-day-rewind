from sqlalchemy import ForeignKey, Index, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

FK = {"ondelete": "RESTRICT", "onupdate": "CASCADE"}


class Artist(Base):
    __tablename__ = "artists"

    artistid: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text)
    uri: Mapped[str] = mapped_column(Text)

    albums: Mapped[list["Album"]] = relationship(back_populates="artist")
    songs: Mapped[list["Song"]] = relationship(back_populates="artist")
    genres: Mapped[list["Genre"]] = relationship(secondary="artistgenres", viewonly=True)


class Genre(Base):
    __tablename__ = "genres"
    __table_args__ = (Index("genres_name_key", "name", unique=True),)

    gid: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text)


class ArtistGenre(Base):
    __tablename__ = "artistgenres"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    artistid: Mapped[int] = mapped_column(ForeignKey("artists.artistid", **FK))
    gid: Mapped[int] = mapped_column(ForeignKey("genres.gid", **FK))


class Album(Base):
    __tablename__ = "albums"

    albumid: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    artistid: Mapped[int] = mapped_column(ForeignKey("artists.artistid", **FK))
    name: Mapped[str] = mapped_column(Text)
    uri: Mapped[str] = mapped_column(Text)

    artist: Mapped[Artist] = relationship(back_populates="albums")
    songs: Mapped[list["Song"]] = relationship(back_populates="album")


class Song(Base):
    __tablename__ = "songs"

    songid: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    explicit: Mapped[bool]
    albumid: Mapped[int] = mapped_column(ForeignKey("albums.albumid", **FK))
    artistid: Mapped[int] = mapped_column(ForeignKey("artists.artistid", **FK))
    name: Mapped[str] = mapped_column(Text)
    uri: Mapped[str] = mapped_column(Text)
    duration_ms: Mapped[int] = mapped_column(Integer)

    album: Mapped[Album] = relationship(back_populates="songs")
    artist: Mapped[Artist] = relationship(back_populates="songs")
