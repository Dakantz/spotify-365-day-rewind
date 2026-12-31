"""Story ("rewind") payload: an ordered list of slides, discriminated by ``kind``."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field

from app.schemas.common import (
    ArtistRef,
    DateRange,
    Model,
    RankedArtist,
    RankedGenre,
    RankedTrack,
    TrackRef,
)
from app.schemas.stats import Persona


class IntroSlide(Model):
    kind: Literal["intro"] = "intro"
    title: str  # e.g. "Your 2026 on repeat"
    user_name: str


class MinutesSlide(Model):
    kind: Literal["minutes"] = "minutes"
    minutes: float
    plays: int
    days_equivalent: float
    previous_minutes: float | None = None


class TopArtistSlide(Model):
    kind: Literal["top_artist"] = "top_artist"
    artist: ArtistRef
    plays: int
    minutes: float
    share: float


class TopArtistsSlide(Model):
    kind: Literal["top_artists"] = "top_artists"
    artists: list[RankedArtist]


class TopTrackSlide(Model):
    kind: Literal["top_track"] = "top_track"
    track: TrackRef
    plays: int
    minutes: float
    first_played: datetime | None = None


class TopTracksSlide(Model):
    kind: Literal["top_tracks"] = "top_tracks"
    tracks: list[RankedTrack]


class GenreSlide(Model):
    kind: Literal["genres"] = "genres"
    genres: list[RankedGenre]


class PersonaSlide(Model):
    kind: Literal["persona"] = "persona"
    persona: Persona
    peak_hour: int
    by_hour: list[float]


class PeakDaySlide(Model):
    kind: Literal["peak_day"] = "peak_day"
    date: date
    minutes: float
    plays: int
    top_track: TrackRef | None = None


class StreakSlide(Model):
    kind: Literal["streak"] = "streak"
    longest: DateRange
    active_days: int
    total_days: int


class DiscoveriesSlide(Model):
    kind: Literal["discoveries"] = "discoveries"
    count: int
    highlight: list[ArtistRef]


class OnRepeatSlide(Model):
    kind: Literal["on_repeat"] = "on_repeat"
    track: TrackRef
    date: date
    plays: int


class OutroSlide(Model):
    kind: Literal["outro"] = "outro"
    minutes: float
    top_artist: ArtistRef | None
    top_track: TrackRef | None
    top_genre: str | None
    persona: Persona | None


Slide = Annotated[
    IntroSlide
    | MinutesSlide
    | TopArtistSlide
    | TopArtistsSlide
    | TopTrackSlide
    | TopTracksSlide
    | GenreSlide
    | PersonaSlide
    | PeakDaySlide
    | StreakSlide
    | DiscoveriesSlide
    | OnRepeatSlide
    | OutroSlide,
    Field(discriminator="kind"),
]


class Rewind(Model):
    title: str
    start: datetime
    end: datetime
    slides: list[Slide]  # slides without data (e.g. no streak) are omitted


class RewindPeriods(Model):
    years: list[int]  # years with at least one play, newest first
