from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

Scope = Literal["me", "global"]
Scale = Literal["hour", "day", "week", "month"]


class Model(BaseModel):
    # In the OpenAPI *response* schemas, fields with a default are still always present, so
    # mark them required (generated clients then type ``image_url: string | null``, not
    # ``image_url?: string | null``). Request schemas keep their optional fields.
    model_config = ConfigDict(
        from_attributes=True, json_schema_serialization_defaults_required=True
    )


class Message(Model):
    message: str


class ErrorResponse(BaseModel):
    """Body of every non-validation error (FastAPI's ``HTTPException`` and Spotify failures)."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    detail: str
    code: str | None = None  # machine-readable, e.g. ``spotify_unavailable`` / ``spotify_auth``


class Health(Model):
    status: Literal["ok"]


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
