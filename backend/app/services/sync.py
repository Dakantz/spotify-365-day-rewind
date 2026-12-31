"""Import a user's recently-played history from Spotify into the database.

The legacy schema has no unique constraint on ``artists.uri`` / ``albums.uri`` / ``songs.uri``,
so catalog rows are created under a transaction-scoped Postgres advisory lock keyed by the URI
(look up → insert while holding the lock → commit). Concurrent syncs therefore never create
duplicates, and the per-track commit keeps lock ordering trivial (song → artist → album), so
deadlocks cannot occur. Plays are inserted with ``ON CONFLICT (time, songid, userid) DO
NOTHING`` which makes every run idempotent.
"""

import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Album, Artist, ArtistGenre, Genre, Play, Song
from app.spotify.catalog import Catalog
from app.spotify.client import SpotifyClient, SpotifyError

log = logging.getLogger(__name__)

PAGE_SIZE = 50
MAX_PAGES = 40  # safety net: Spotify only keeps ~50 recent plays, but never loop forever


def parse_played_at(value: str) -> datetime:
    """ISO 8601 (``2024-05-01T12:00:00.123Z``) -> naive UTC truncated to milliseconds."""
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is not None:
        dt = dt.astimezone(UTC).replace(tzinfo=None)
    return dt.replace(microsecond=dt.microsecond // 1000 * 1000)


def to_ms(dt: datetime) -> int:
    """Naive UTC datetime -> unix epoch milliseconds."""
    return int(dt.replace(tzinfo=UTC).timestamp() * 1000)


class SyncService:
    def __init__(
        self, session: AsyncSession, spotify: SpotifyClient, catalog: Catalog | None = None
    ) -> None:
        self.session = session
        self.spotify = spotify
        self.catalog = catalog
        # uri -> primary key, for this run
        self._artists: dict[str, int] = {}
        self._albums: dict[str, int] = {}
        self._songs: dict[str, int] = {}
        self.new_songids: list[int] = []  # songs created by this run (for audio analysis)

    # -- catalog rows -----------------------------------------------------------------------
    async def _lock(self, uri: str) -> None:
        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"rewind:{uri}"}
        )

    async def _find(self, model: type, uri: str) -> int | None:
        pk = model.__mapper__.primary_key[0]
        return (
            await self.session.execute(select(pk).where(model.uri == uri).order_by(pk).limit(1))
        ).scalar_one_or_none()

    async def ensure_artist(self, artist: dict[str, Any]) -> int:
        uri = artist["uri"]
        if uri in self._artists:
            return self._artists[uri]
        artistid = await self._find(Artist, uri)
        if artistid is None:
            await self._lock(uri)
            artistid = await self._find(Artist, uri)
        if artistid is None:
            full = await self._fetch_artist(uri)
            row = Artist(name=full.get("name") or artist.get("name") or "", uri=uri)
            self.session.add(row)
            await self.session.flush()
            artistid = row.artistid
            await self._link_genres(artistid, full.get("genres") or [])
            if self.catalog is not None and full.get("images") is not None:
                await self.catalog.remember_artist(full)
        self._artists[uri] = artistid
        return artistid

    async def _fetch_artist(self, uri: str) -> dict[str, Any]:
        try:
            return await self.spotify.artist(uri)
        except SpotifyError as e:  # genres are a nice-to-have; the track carries the name
            log.warning("artist lookup %s failed: %s", uri, e)
            return {}

    async def _link_genres(self, artistid: int, names: list[str]) -> None:
        names = list(dict.fromkeys(n for n in names if n))
        if not names:
            return
        await self.session.execute(
            insert(Genre).values([{"name": n} for n in names]).on_conflict_do_nothing()
        )
        gids = (
            await self.session.execute(select(Genre.gid).where(Genre.name.in_(names)))
        ).scalars()
        self.session.add_all(ArtistGenre(artistid=artistid, gid=gid) for gid in gids)
        await self.session.flush()

    async def ensure_album(self, album: dict[str, Any], artistid: int) -> int:
        uri = album["uri"]
        if uri in self._albums:
            return self._albums[uri]
        albumid = await self._find(Album, uri)
        if albumid is None:
            await self._lock(uri)
            albumid = await self._find(Album, uri)
        if albumid is None:
            row = Album(name=album.get("name") or "", uri=uri, artistid=artistid)
            self.session.add(row)
            await self.session.flush()
            albumid = row.albumid
        self._albums[uri] = albumid
        return albumid

    async def ensure_song(self, track: dict[str, Any]) -> int:
        """Return the songid for a full Spotify track object, creating rows as needed."""
        uri = track["uri"]
        if uri in self._songs:
            return self._songs[uri]
        songid = await self._find(Song, uri)
        if songid is None:
            await self._lock(uri)
            songid = await self._find(Song, uri)
            if songid is None:
                artistid = await self.ensure_artist(track["artists"][0])
                albumid = await self.ensure_album(track["album"], artistid)
                row = Song(
                    name=track.get("name") or "",
                    uri=uri,
                    explicit=bool(track.get("explicit")),
                    duration_ms=int(track.get("duration_ms") or 0),
                    albumid=albumid,
                    artistid=artistid,
                )
                self.session.add(row)
                await self.session.flush()
                songid = row.songid
                self.new_songids.append(songid)
            # release the advisory locks as early as possible
            await self.session.commit()
        self._songs[uri] = songid
        return songid

    # -- plays ------------------------------------------------------------------------------
    async def add_plays(self, userid: int, items: list[dict[str, Any]]) -> int:
        """Store recently-played items; returns the number of new plays."""
        rows = []
        for item in items:
            track = item.get("track")
            if (
                not track
                or track.get("is_local")
                or not track.get("uri", "").startswith("spotify:track:")
            ):
                continue
            if self.catalog is not None:
                await self.catalog.remember_track(track)
            songid = await self.ensure_song(track)
            rows.append(
                {"time": parse_played_at(item["played_at"]), "songid": songid, "userid": userid}
            )
        if not rows:
            return 0
        result = await self.session.execute(
            insert(Play)
            .values(rows)
            .on_conflict_do_nothing(index_elements=["time", "songid", "userid"])
            .returning(Play.playid)
        )
        inserted = len(result.all())
        await self.session.commit()
        return inserted

    async def last_play(self, userid: int) -> datetime | None:
        return (
            await self.session.execute(select(func.max(Play.time)).where(Play.userid == userid))
        ).scalar_one()

    async def sync_user(self, userid: int) -> int:
        """Incremental sync: everything played after the newest stored play."""
        last = await self.last_play(userid)
        after = to_ms(last) if last else None
        added = 0
        for _ in range(MAX_PAGES):
            page = await self.spotify.recently_played(after=after, limit=PAGE_SIZE)
            items = page.get("items") or []
            added += await self.add_plays(userid, items)
            nxt = (page.get("cursors") or {}).get("after")
            if not page.get("next") or not nxt or len(items) < PAGE_SIZE or str(nxt) == str(after):
                break
            after = int(nxt)
        log.info("sync user %s: %s new plays", userid, added)
        return added

    async def init_user(self, userid: int) -> int:
        """Initial import: page backwards through everything Spotify still has."""
        before: int | None = None
        added = 0
        for _ in range(MAX_PAGES):
            page = await self.spotify.recently_played(before=before, limit=PAGE_SIZE)
            items = page.get("items") or []
            added += await self.add_plays(userid, items)
            nxt = (page.get("cursors") or {}).get("before")
            if not page.get("next") or not nxt or not items or str(nxt) == str(before):
                break
            before = int(nxt)
        log.info("init user %s: %s plays imported", userid, added)
        return added
