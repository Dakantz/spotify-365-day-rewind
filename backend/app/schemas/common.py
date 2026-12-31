from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

Scope = Literal["me", "global"]
Scale = Literal["hour", "day", "week", "month"]


class Model(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Message(Model):
    message: str


class TrackRef(Model):
    id: str  # spotify id
    uri: str
    name: str
    artist_id: str
    artist_name: str
    album_id: str
    album_name: str
    image_url: str | None = None
    duration_ms: int
    explicit: bool


class ArtistRef(Model):
    id: str
    uri: str
    name: str
    image_url: str | None = None
    genres: list[str] = []


class AlbumRef(Model):
    id: str
    uri: str
    name: str
    artist_name: str
    image_url: str | None = None


class PublicUser(Model):
    id: str  # spotify user id
    name: str
    image_url: str | None = None


class RankedTrack(Model):
    rank: int
    track: TrackRef
    plays: int
    minutes: float


class RankedArtist(Model):
    rank: int
    artist: ArtistRef
    plays: int
    minutes: float


class RankedAlbum(Model):
    rank: int
    album: AlbumRef
    plays: int
    minutes: float


class RankedGenre(Model):
    rank: int
    genre: str
    plays: int
    minutes: float
    share: float  # 0..1 of total minutes in the period


class RecentPlay(Model):
    played_at: datetime
    track: TrackRef


class DateRange(Model):
    start: date
    end: date
    length: int  # days
