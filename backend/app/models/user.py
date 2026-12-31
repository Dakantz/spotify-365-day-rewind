from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, ForeignKey, Index, Integer, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.music import FK, Song


class User(Base):
    __tablename__ = "users"

    userid: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text)
    token: Mapped[str] = mapped_column(Text)
    refreshtoken: Mapped[str] = mapped_column(Text)
    redirecturl: Mapped[str] = mapped_column(Text)
    uri: Mapped[str] = mapped_column(Text)
    report_weekly: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false"), default=False
    )
    report_monthly: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false"), default=False
    )
    allow_public_display: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false"), default=False
    )

    plays: Mapped[list["Play"]] = relationship(back_populates="user")
    playlists: Mapped[list["Playlist"]] = relationship(back_populates="user")

    @property
    def spotify_id(self) -> str:
        """``spotify:user:abc`` -> ``abc`` (the public id used in URLs)."""
        return self.uri.split(":")[-1]


class Play(Base):
    __tablename__ = "plays"
    __table_args__ = (
        Index("plays_time_songid_userid_key", "time", "songid", "userid", unique=True),
    )

    playid: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    time: Mapped[datetime]
    songid: Mapped[int] = mapped_column(ForeignKey("songs.songid", **FK))
    userid: Mapped[int] = mapped_column(ForeignKey("users.userid", **FK))

    song: Mapped[Song] = relationship()
    user: Mapped[User] = relationship(back_populates="plays")


class Playlist(Base):
    __tablename__ = "playlists"

    playlistid: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    userid: Mapped[int] = mapped_column(ForeignKey("users.userid", **FK))
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created: Mapped[datetime] = mapped_column(server_default=text("CURRENT_TIMESTAMP"))
    last_update: Mapped[datetime] = mapped_column(server_default=text("CURRENT_TIMESTAMP"))
    uri: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"), default=True)

    user: Mapped[User] = relationship(back_populates="playlists")
