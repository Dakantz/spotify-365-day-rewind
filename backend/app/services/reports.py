"""Weekly / monthly listening report mails."""

import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.services import top
from app.services.enrich import artist_refs, track_refs
from app.services.mailer import Mailer
from app.spotify.catalog import Catalog

log = logging.getLogger(__name__)

Resolution = Literal["weekly", "monthly"]
TOP_N = 5


@dataclass
class ReportEntry:
    rank: int
    name: str
    plays: int
    minutes: float
    subtitle: str = ""  # artist name for songs
    image_url: str | None = None


@dataclass
class Report:
    resolution: Resolution
    start: datetime
    end: datetime  # exclusive
    plays: int
    minutes: float
    top_artists: list[ReportEntry] = field(default_factory=list)
    top_songs: list[ReportEntry] = field(default_factory=list)

    @property
    def period_label(self) -> str:
        last = self.end - timedelta(days=1)
        if self.resolution == "monthly":
            return f"{self.start:%B %Y}"
        return f"{self.start:%b %-d} – {last:%b %-d, %Y}"

    def context(self, user: User) -> dict:
        data = asdict(self)
        return {
            "user": {"name": user.name},
            **data,
            "period_label": self.period_label,
            "hours": round(self.minutes / 60, 1),
            "top_artist": data["top_artists"][0] if self.top_artists else None,
            "top_song": data["top_songs"][0] if self.top_songs else None,
        }


def report_period(resolution: Resolution, now: datetime) -> tuple[datetime, datetime]:
    """Weekly: the 7 full days before today. Monthly: the previous calendar month."""
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if resolution == "weekly":
        return today - timedelta(days=7), today
    end = today.replace(day=1)
    start = (end - timedelta(days=1)).replace(day=1)
    return start, end


async def build_report(
    session: AsyncSession,
    user: User,
    resolution: Resolution,
    now: datetime,
    catalog: Catalog | None = None,
) -> Report:
    start, end = report_period(resolution, now)
    total = await top.totals(session, start, end, user.userid)
    report = Report(resolution, start, end, total.plays, total.minutes)
    if not total.plays:
        return report

    artists = await top.top_artists(session, start, end, user.userid, limit=TOP_N)
    arefs = await artist_refs(session, catalog, [a.id for a in artists])
    report.top_artists = [
        ReportEntry(i, arefs[a.id].name, a.plays, round(a.minutes), image_url=arefs[a.id].image_url)
        for i, a in enumerate(artists, 1)
        if a.id in arefs
    ]
    songs = await top.top_songs(session, start, end, user.userid, limit=TOP_N)
    srefs = await track_refs(session, catalog, [s.id for s in songs])
    report.top_songs = [
        ReportEntry(
            i,
            srefs[s.id].name,
            s.plays,
            round(s.minutes),
            subtitle=srefs[s.id].artist_name,
            image_url=srefs[s.id].image_url,
        )
        for i, s in enumerate(songs, 1)
        if s.id in srefs
    ]
    return report


async def send_reports(
    session: AsyncSession,
    mailer: Mailer,
    resolution: Resolution,
    now: datetime,
    catalog: Catalog | None = None,
) -> int:
    """Mail the report to every subscribed user with plays in the period; returns mails sent."""
    flag = User.report_weekly if resolution == "weekly" else User.report_monthly
    users = (await session.execute(select(User).where(flag.is_(True)))).scalars().all()
    sent = 0
    for user in users:
        try:
            report = await build_report(session, user, resolution, now, catalog)
            if not report.plays:
                continue
            await mailer.send(
                user.name,
                user.email,
                f"[365 days of rewind] Your {resolution} report",
                "report.html",
                report.context(user),
            )
            sent += 1
        except Exception:
            log.exception("%s report for user %s failed", resolution, user.userid)
    return sent
