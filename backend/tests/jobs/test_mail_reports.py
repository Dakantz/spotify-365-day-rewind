from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.jobs import tasks
from app.services.mailer import Mailer
from app.services.reports import build_report, report_period, send_reports
from tests.factories import Factory
from tests.jobs.conftest import RecordingMailer

NOW = datetime(2026, 12, 27, 8, 5)  # a Sunday


def test_report_periods() -> None:
    assert report_period("weekly", NOW) == (datetime(2026, 12, 20), datetime(2026, 12, 27))
    assert report_period("monthly", datetime(2027, 1, 1, 8, 5)) == (
        datetime(2026, 12, 1),
        datetime(2027, 1, 1),
    )
    assert report_period("monthly", datetime(2026, 3, 1, 8)) == (
        datetime(2026, 2, 1),
        datetime(2026, 3, 1),
    )


async def seed(factory: Factory):
    me = await factory.user("Mia", report_weekly=True)
    other = await factory.user("Other", report_weekly=True)
    nobody = await factory.user("Quiet", report_weekly=False)
    a1, a2 = await factory.artist("Aurora"), await factory.artist("Bonobo")
    s1 = await factory.song("Runaway", a1, duration_ms=240_000)
    s2 = await factory.song("Cirrus", a2, duration_ms=360_000)
    s3 = await factory.song("Queendom", a1, duration_ms=180_000)
    d = datetime(2026, 12, 22, 12)
    await factory.plays(me, s1, [d, d + timedelta(hours=1), d + timedelta(hours=2)])
    await factory.plays(me, s2, [d, d + timedelta(days=1)])
    await factory.plays(me, s3, [d + timedelta(hours=5)])
    await factory.plays(me, s2, [datetime(2026, 12, 27, 1)])  # after the window
    await factory.plays(me, s2, [datetime(2026, 12, 19, 23)])  # before the window
    await factory.plays(other, s2, [d])
    return me, other, nobody


async def test_build_report(session: AsyncSession, factory: Factory) -> None:
    me, _, _ = await seed(factory)
    report = await build_report(session, me, "weekly", NOW)

    assert report.plays == 6
    assert report.minutes == pytest.approx(3 * 4 + 2 * 6 + 3, abs=0.1)
    assert [(e.name, e.plays) for e in report.top_artists] == [("Aurora", 4), ("Bonobo", 2)]
    assert [(e.name, e.subtitle, e.plays) for e in report.top_songs] == [
        ("Runaway", "Aurora", 3),
        ("Cirrus", "Bonobo", 2),
        ("Queendom", "Aurora", 1),
    ]
    assert report.top_songs[0].rank == 1
    ctx = report.context(me)
    assert ctx["top_artist"]["name"] == "Aurora"
    assert ctx["period_label"] == "Dec 20 – Dec 26, 2026"
    assert ctx["hours"] == 0.5


async def test_send_reports_only_to_subscribers_with_plays(
    session: AsyncSession, factory: Factory
) -> None:
    me, other, _ = await seed(factory)
    await factory.user("Silent", report_weekly=True)  # subscribed, but no plays
    mailer = RecordingMailer()

    assert await send_reports(session, mailer, "weekly", NOW) == 2
    recipients = sorted(m["To"] for m in mailer.sent)
    assert recipients == sorted([f"Mia <{me.email}>", f"Other <{other.email}>"])
    html = mailer.html(next(i for i, m in enumerate(mailer.sent) if me.email in m["To"]))
    assert "Hey Mia" in html and "Runaway" in html and "Aurora" in html
    assert mailer.sent[0]["Subject"] == "[365 days of rewind] Your weekly report"


async def test_monthly_task_uses_monthly_flag(factory: Factory, ctx: dict) -> None:
    await seed(factory)  # nobody subscribed to monthly
    assert await tasks.monthly_reports(ctx) == 0
    assert ctx["mailer"].sent == []


# -- templates -------------------------------------------------------------------------------
def test_report_template_renders() -> None:
    entry = {"rank": 1, "name": "Song <b>", "plays": 1234, "minutes": 3, "subtitle": "Art"}
    html = Mailer().render(
        "report.html",
        {
            "user": {"name": "Mia"},
            "resolution": "weekly",
            "period_label": "Dec 20 – Dec 26, 2026",
            "plays": 1234,
            "minutes": 4567.8,
            "hours": 76.1,
            "top_artists": [{**entry, "image_url": "https://img/x.jpg"}],
            "top_songs": [entry],
            "top_artist": entry,
            "top_song": entry,
        },
    )
    assert "4,568" in html and "1,234" in html
    assert "Song &lt;b&gt;" in html  # autoescaped
    assert "https://img/x.jpg" in html
    assert "#1ed760" in html and "<table" in html


def test_export_and_deletion_templates_render() -> None:
    m = Mailer()
    assert "Hello Mia" in m.render("export.html", {"user": {"name": "Mia"}})
    html = m.render(
        "deletion.html", {"user": {"name": "Mia"}, "stats": {"minutes": 9876.5, "plays": 5}}
    )
    assert "Bye, Mia" in html and "9,876" in html


async def test_mailer_logs_instead_of_sending_without_smtp(tmp_path) -> None:
    att = tmp_path / "a.zip"
    att.write_bytes(b"PK\x05\x06" + b"\0" * 18)
    with patch("aiosmtplib.send", new=AsyncMock()) as smtp:
        msg = await Mailer().send(
            "Mia", "mia@example.com", "Hi", "export.html", {"user": {"name": "Mia"}}, [att]
        )
    smtp.assert_not_called()
    assert msg["To"] == "Mia <mia@example.com>"
    names = [p.get_filename() for p in msg.iter_attachments()]
    assert names == ["a.zip"]


async def test_mailer_sends_via_smtp_when_configured() -> None:
    settings = Settings(smtp_host="smtp.example.com", smtp_port=587, smtp_user="u", smtp_pass="p")
    with patch("aiosmtplib.send", new=AsyncMock()) as smtp:
        await Mailer(settings).send(
            "Mia", "m@example.com", "Hi", "export.html", {"user": {"name": "M"}}
        )
    kwargs = smtp.call_args.kwargs
    assert kwargs["hostname"] == "smtp.example.com"
    assert kwargs["start_tls"] is True and kwargs["use_tls"] is False
    assert kwargs["username"] == "u"
