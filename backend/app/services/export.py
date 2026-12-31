"""Data export: every play as CSV plus the user's profile, zipped for the export mail."""

import asyncio
import csv
import json
import zipfile
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Album, Artist, Play, Song, User

PAGE_SIZE = 1000
CSV_COLUMNS = [
    "time",
    "songid",
    "song",
    "song_uri",
    "explicit",
    "duration",
    "artistid",
    "artist",
    "albumid",
    "album",
]
# Never put credentials into an export file.
USER_FIELDS = [
    "userid",
    "name",
    "email",
    "uri",
    "report_weekly",
    "report_monthly",
    "allow_public_display",
]


def user_json(user: User) -> dict:
    return {"user": {f: getattr(user, f) for f in USER_FIELDS}}


async def write_plays_csv(session: AsyncSession, userid: int, path: Path) -> int:
    """Stream the plays (keyset-paginated by playid) into ``path``; returns the row count."""
    q = (
        select(
            Play.playid,
            Play.time,
            Play.songid,
            Song.name,
            Song.uri,
            Song.explicit,
            Song.duration_ms,
            Artist.uri,
            Artist.name,
            Album.uri,
            Album.name,
        )
        .join(Song, Song.songid == Play.songid)
        .join(Artist, Artist.artistid == Song.artistid)
        .join(Album, Album.albumid == Song.albumid)
        .where(Play.userid == userid)
        .order_by(Play.playid)
        .limit(PAGE_SIZE)
    )
    fh = await asyncio.to_thread(path.open, "w", newline="", encoding="utf-8")
    count, last_id = 0, 0
    try:
        writer = csv.writer(fh)
        writer.writerow(CSV_COLUMNS)
        while True:
            rows = (await session.execute(q.where(Play.playid > last_id))).all()
            if not rows:
                break
            writer.writerows([r[1].isoformat(timespec="milliseconds") + "Z", *r[2:]] for r in rows)
            count += len(rows)
            last_id = rows[-1][0]
            if len(rows) < PAGE_SIZE:
                break
    finally:
        await asyncio.to_thread(fh.close)
    return count


def _zip(target: Path, files: list[Path]) -> None:
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for f in files:
            zf.write(f, arcname=f.name)


async def build_export(session: AsyncSession, user: User, workdir: Path) -> Path:
    """Write ``plays.csv`` + ``user.json`` into ``workdir`` and return the zip's path."""
    plays = workdir / "plays.csv"
    await write_plays_csv(session, user.userid, plays)
    info = workdir / "user.json"
    await asyncio.to_thread(info.write_text, json.dumps(user_json(user), indent=2), "utf-8")
    archive = workdir / "365-days-of-rewind-export.zip"
    await asyncio.to_thread(_zip, archive, [plays, info])
    return archive
