import csv
import io
import json
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.jobs import tasks
from app.models import Artist, Play, Playlist, Song, User
from app.services import export
from tests.factories import Factory


async def test_build_export_zip(
    session: AsyncSession, factory: Factory, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(export, "PAGE_SIZE", 2)  # exercise pagination
    me, other = await factory.user("Mia"), await factory.user("Other")
    artist = await factory.artist("Aurora")
    song = await factory.song("Runaway", artist, duration_ms=240_000, explicit=True)
    times = [datetime(2026, 1, 1, 12, 0, 0, 123000) + timedelta(hours=h) for h in range(5)]
    await factory.plays(me, song, times)
    await factory.plays(other, song, [datetime(2026, 1, 2)])

    archive = await export.build_export(session, me, tmp_path)

    with zipfile.ZipFile(archive) as zf:
        assert sorted(zf.namelist()) == ["plays.csv", "user.json"]
        rows = list(csv.DictReader(io.StringIO(zf.read("plays.csv").decode())))
        info = json.loads(zf.read("user.json"))
    assert len(rows) == 5
    assert rows[0] == {
        "time": "2026-01-01T12:00:00.123Z",
        "songid": str(song.songid),
        "song": "Runaway",
        "song_uri": song.uri,
        "explicit": "True",
        "duration": "240000",
        "artistid": artist.uri,
        "artist": "Aurora",
        "albumid": rows[0]["albumid"],
        "album": "Runaway (album)",
    }
    assert info["user"]["name"] == "Mia" and info["user"]["email"] == me.email
    assert "token" not in info["user"] and "refreshtoken" not in info["user"]


async def test_export_task_mails_zip_and_cleans_up(
    factory: Factory, ctx: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "export_dir", str(tmp_path / "exports"))
    me = await factory.user("Mia")
    await factory.plays(me, await factory.song(), [datetime(2026, 1, 1)])

    assert await tasks.export_user(ctx, me.userid) is True

    msg = ctx["mailer"].sent[-1]
    assert msg["Subject"] == "[365 days of rewind] Export of your activity"
    (att,) = list(msg.iter_attachments())
    with zipfile.ZipFile(io.BytesIO(att.get_content())) as zf:
        assert "plays.csv" in zf.namelist()
    assert list((tmp_path / "exports").iterdir()) == []  # temp dir removed
    assert await tasks.export_user(ctx, 999) is False


async def test_delete_task_removes_user_data(
    session: AsyncSession, factory: Factory, ctx: dict
) -> None:
    me, other = await factory.user("Mia"), await factory.user("Other")
    song = await factory.song("Runaway", duration_ms=120_000)
    await factory.plays(me, song, [datetime(2026, 1, 1), datetime(2026, 1, 2)])
    await factory.plays(other, song, [datetime(2026, 1, 1)])
    session.add(Playlist(userid=me.userid, parameters={"name": "x"}, uri="spotify:playlist:x"))
    await session.commit()
    my_id = me.userid

    assert await tasks.delete_user(ctx, my_id) is True

    session.expire_all()
    assert await session.get(User, my_id) is None
    count = lambda m, *w: select(func.count()).select_from(m).where(*w)  # noqa: E731
    assert (await session.execute(count(Play, Play.userid == my_id))).scalar_one() == 0
    assert (await session.execute(count(Playlist))).scalar_one() == 0
    # other users and the shared catalog are untouched
    assert (await session.execute(count(Play))).scalar_one() == 1
    assert (await session.execute(count(Song))).scalar_one() == 1
    assert (await session.execute(count(Artist))).scalar_one() == 1

    msg = ctx["mailer"].sent[-1]
    assert msg["Subject"] == "[365 days of rewind] Deletion :("
    html = ctx["mailer"].html()
    assert "Bye, Mia" in html and ">4<" in html  # 2 plays x 2 minutes

    assert await tasks.delete_user(ctx, my_id) is False  # idempotent
