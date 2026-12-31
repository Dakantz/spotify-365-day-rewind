from datetime import date, datetime
from typing import Literal

from app.schemas.common import ArtistRef, DateRange, Model, RankedTrack, Scale, TrackRef


class PeriodTotals(Model):
    plays: int
    minutes: float


class Summary(Model):
    start: datetime
    end: datetime
    plays: int
    minutes: float
    unique_tracks: int
    unique_artists: int
    unique_albums: int
    active_days: int
    avg_minutes_per_active_day: float
    new_artists: int  # first ever play of the artist falls inside the period (scope=me only)
    explicit_share: float  # 0..1 of plays
    avg_track_minutes: float
    previous: PeriodTotals | None = None  # the equally long period right before `start`


class TimelinePoint(Model):
    start: datetime
    plays: int
    minutes: float


class Timeline(Model):
    scale: Scale
    points: list[TimelinePoint]  # ascending by start, gaps filled with zeros


Persona = Literal["early_bird", "daytime", "evening", "night_owl"]


class Rhythm(Model):
    heatmap: list[list[float]]  # [7][24] minutes; weekday 0 = Monday, bucketed in `tz`
    by_hour: list[float]  # 24 minutes
    by_weekday: list[float]  # 7 minutes
    peak_hour: int | None
    peak_weekday: int | None
    persona: Persona | None
    tz: str  # IANA tz used for bucketing (query param `tz`, default UTC)


class CalendarDay(Model):
    date: date
    plays: int
    minutes: float


class Calendar(Model):
    year: int
    days: list[CalendarDay]  # only days with plays
    max_minutes: float
    total_minutes: float


class Streaks(Model):
    current: DateRange | None
    longest: DateRange | None


class Discovery(Model):
    artist: ArtistRef
    first_played: datetime
    plays: int


class Discoveries(Model):
    count: int
    artists: list[Discovery]


class RepeatDay(Model):
    track: TrackRef
    date: date
    plays: int


class ArtistDetail(Model):
    artist: ArtistRef
    plays: int
    minutes: float
    first_played: datetime | None
    last_played: datetime | None
    rank: int | None  # position among your artists in the period
    share: float  # of your minutes in the period
    timeline: list[TimelinePoint]  # monthly
    top_tracks: list[RankedTrack]
    listener_rank: int | None  # your position on the public leaderboard for this artist
    listeners: int  # number of public listeners in the period


class NowPlaying(Model):
    is_playing: bool
    track: TrackRef | None = None
    progress_ms: int | None = None
