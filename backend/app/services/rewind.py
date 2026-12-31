"""The yearly "rewind" story: an ordered list of slides built from :mod:`app.services.stats`.

Slide order: intro, minutes, top_artist, top_artists, top_track, top_tracks, genres, persona,
peak_day, streak, discoveries, on_repeat, outro. Slides without data are omitted:
everything but intro/outro needs at least one play; the top-5 lists need at least two entries
(otherwise they would repeat the single top slide); the streak slide needs a run of 2+ days;
discoveries need a newly found artist; on_repeat needs a track played 2+ times in one day.
"""

from datetime import datetime

from sqlalchemy import extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Play, Song, User
from app.schemas.rewind import (
    DiscoveriesSlide,
    GenreSlide,
    IntroSlide,
    MinutesSlide,
    OnRepeatSlide,
    OutroSlide,
    PeakDaySlide,
    PersonaSlide,
    Rewind,
    RewindPeriods,
    Slide,
    StreakSlide,
    TopArtistSlide,
    TopArtistsSlide,
    TopTrackSlide,
    TopTracksSlide,
)
from app.services import stats
from app.services.enrich import track_refs
from app.services.stats import Window
from app.services.timeutil import ONE_US, days_between, local_sql, to_local, utcnow, year_bounds
from app.spotify.catalog import Catalog

TOP_N = 5


async def years(session: AsyncSession, userid: int, tz: str = "UTC") -> RewindPeriods:
    year = extract("year", local_sql(Play.time, tz))
    sub = select(year.label("y")).where(Play.userid == userid).subquery()
    rows = await session.execute(select(sub.c.y).distinct().order_by(sub.c.y.desc()))
    return RewindPeriods(years=[int(y) for y in rows.scalars()])


def year_window(userid: int, year: int, tz: str) -> Window:
    start, end = year_bounds(year, tz)
    return Window(start, end, userid, tz)


async def _first_played(session: AsyncSession, userid: int, track_uri: str) -> datetime | None:
    q = (
        select(func.min(Play.time))
        .join(Song, Song.songid == Play.songid)
        .where(Play.userid == userid, Song.uri == track_uri)
    )
    return (await session.execute(q)).scalar_one()


async def build(
    session: AsyncSession,
    user: User,
    w: Window,
    catalog: Catalog | None,
    *,
    title: str = "Your rewind",
    now: datetime | None = None,
) -> Rewind:
    assert w.userid == user.userid
    now = now or utcnow()
    slides: list[Slide] = [IntroSlide(title=title, user_name=user.name)]

    total = await stats.totals(session, w)
    top_artists = await stats.top_artists(session, w, catalog, limit=TOP_N)
    top_tracks = await stats.top_tracks(session, w, catalog, limit=TOP_N)
    genres = await stats.top_genres(session, w, limit=TOP_N)
    rhythm = await stats.rhythm(session, w) if total.plays else None

    if total.plays:
        prev = await stats.totals(session, w.previous())
        slides.append(
            MinutesSlide(
                minutes=total.minutes,
                plays=total.plays,
                days_equivalent=round(total.minutes / 1440, 2),
                previous_minutes=prev.minutes if prev.plays else None,
            )
        )
    if top_artists:
        top = top_artists[0]
        slides.append(
            TopArtistSlide(
                artist=top.artist,
                plays=top.plays,
                minutes=top.minutes,
                share=stats.ratio(top.minutes, total.minutes),
            )
        )
    if len(top_artists) > 1:
        slides.append(TopArtistsSlide(artists=top_artists))
    if top_tracks:
        top_t = top_tracks[0]
        slides.append(
            TopTrackSlide(
                track=top_t.track,
                plays=top_t.plays,
                minutes=top_t.minutes,
                first_played=await _first_played(session, user.userid, top_t.track.uri),
            )
        )
    if len(top_tracks) > 1:
        slides.append(TopTracksSlide(tracks=top_tracks))
    if genres:
        slides.append(GenreSlide(genres=genres))
    if rhythm is not None and rhythm.persona is not None and rhythm.peak_hour is not None:
        slides.append(
            PersonaSlide(persona=rhythm.persona, peak_hour=rhythm.peak_hour, by_hour=rhythm.by_hour)
        )

    peak = await stats.peak_day(session, w)
    if peak is not None:
        day, plays, minutes, songid = peak
        refs = await track_refs(session, catalog, [songid] if songid else [])
        slides.append(
            PeakDaySlide(date=day, minutes=minutes, plays=plays, top_track=refs.get(songid or -1))
        )

    islands = await stats.streak_islands(session, w)
    best = stats.longest(islands)
    if best is not None and best.length > 1:
        first_day = to_local(w.start, w.tz).date()
        last_day = to_local(min(w.end, max(now, w.start + ONE_US)) - ONE_US, w.tz).date()
        slides.append(
            StreakSlide(
                longest=best,
                active_days=stats.active_day_count(islands),
                total_days=days_between(first_day, last_day),
            )
        )

    found = await stats.discoveries(session, w, catalog, limit=3)
    if found.count:
        slides.append(
            DiscoveriesSlide(count=found.count, highlight=[d.artist for d in found.artists])
        )

    repeat = await stats.repeats(session, w, catalog, limit=1)
    if repeat:
        slides.append(
            OnRepeatSlide(track=repeat[0].track, date=repeat[0].date, plays=repeat[0].plays)
        )

    slides.append(
        OutroSlide(
            minutes=total.minutes,
            top_artist=top_artists[0].artist if top_artists else None,
            top_track=top_tracks[0].track if top_tracks else None,
            top_genre=genres[0].genre if genres else None,
            persona=rhythm.persona if rhythm else None,
        )
    )
    return Rewind(title=title, start=w.start, end=w.end, slides=slides)
