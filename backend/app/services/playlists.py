"""Generated Spotify playlists (port of the legacy ``PlaylistCreator``).

Modes:

* ``TOP`` – the most played songs (personal or global) over ``timespan_ms``; optional
  ``TOP_UPBEAT`` / ``TOP_CHILL`` filtering by audio-feature distance to a target vector.
* ``COLLABORATIVE`` – a blend of liked + most played songs of you and public ``with_user`` users.
* ``RECOMMENDATIONS`` – Spotify recommendations seeded with your top songs/artists (falls back
  to ``REDISCOVER`` if the endpoint is unavailable for the app).
* ``REDISCOVER`` – songs you played a lot before the timespan but not within it.
"""

import logging
import math
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Playlist, Song, User
from app.schemas.common import TrackRef
from app.schemas.playlist import PlaylistOut, PlaylistParams
from app.services import top
from app.services.enrich import load_artists, track_refs
from app.services.spotify_session import spotify_for_user
from app.spotify.catalog import Catalog, _best_image
from app.spotify.client import SpotifyClient, SpotifyError, id_from_uri

log = logging.getLogger(__name__)

PLAYLIST_ITEMS = 30
SONGS_CONSIDERED = 200
COLLAB_LENGTH = 300  # ranks considered per user (half liked, half most played)
COLLAB_ITEMS = 50

Features = dict[str, float]
TARGET_CHILL: Features = {
    "acousticness": 0.9,
    "danceability": 0.3,
    "energy": 0.2,
    "instrumentalness": 0.8,
}
TARGET_UPBEAT: Features = {
    "acousticness": 0.3,
    "danceability": 0.9,
    "energy": 0.8,
    "instrumentalness": 0.2,
}
# Fewer songs with known features than this -> plain TOP order instead of a filtered list.
MIN_KNOWN_FEATURES = 10
TARGETS = {"TOP_CHILL": TARGET_CHILL, "TOP_UPBEAT": TARGET_UPBEAT}

REFRESH_INTERVALS = {
    "DAILY": timedelta(days=1),
    "WEEKLY": timedelta(days=7),
    "MONTHLY": timedelta(days=30),
}
# The refresh cron runs once a day; a little slack keeps a daily playlist from being skipped
# because yesterday's refresh finished a few minutes later than today's check.
REFRESH_SLACK = timedelta(hours=2)


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def parse_params(raw: dict[str, Any]) -> PlaylistParams | None:
    """Load ``playlists.parameters`` (legacy rows may carry ``null`` for optional keys)."""
    try:
        return PlaylistParams.model_validate({k: v for k, v in raw.items() if v is not None})
    except ValidationError:
        return None


def is_due(params: PlaylistParams, last_update: datetime, now: datetime) -> bool:
    interval = REFRESH_INTERVALS.get(params.refreshEvery)
    return interval is not None and now - last_update >= interval - REFRESH_SLACK


def playlist_out(row: Playlist) -> PlaylistOut | None:
    params = parse_params(row.parameters or {})
    if params is None:
        return None
    return PlaylistOut(
        id=row.playlistid,
        uri=row.uri,
        url=f"https://open.spotify.com/playlist/{id_from_uri(row.uri)}",
        params=params,
        created=row.created,
        last_update=row.last_update,
        active=row.active,
    )


def track_ref_from_spotify(track: dict[str, Any]) -> TrackRef:
    artist = (track.get("artists") or [{}])[0]
    album = track.get("album") or {}
    return TrackRef(
        id=track.get("id") or id_from_uri(track["uri"]),
        uri=track["uri"],
        name=track.get("name") or "",
        artist_id=artist.get("id") or id_from_uri(artist.get("uri", "")),
        artist_name=artist.get("name") or "",
        album_id=album.get("id") or id_from_uri(album.get("uri", "")),
        album_name=album.get("name") or "",
        image_url=_best_image(album.get("images")),
        duration_ms=int(track.get("duration_ms") or 0),
        explicit=bool(track.get("explicit")),
    )


def feature_distance(features: dict[str, Any], target: Features) -> float:
    return math.sqrt(
        sum(
            (value - float(features[key])) ** 2
            for key, value in target.items()
            if features.get(key) is not None
        )
    )


def pick_closest(
    candidates: list[TrackRef],
    features: dict[str, dict[str, Any]],
    target: Features,
    size: int = PLAYLIST_ITEMS,
    min_known: int = MIN_KNOWN_FEATURES,
) -> list[TrackRef] | None:
    """The ``size`` candidates closest to ``target`` in their original (rank) order.

    Candidates without features are unknown and left out of the scoring; ``None`` when fewer
    than ``min_known`` candidates have features (the caller then falls back to plain TOP).
    """
    scored = [
        (feature_distance(features[t.uri], target), idx)
        for idx, t in enumerate(candidates)
        if t.uri in features
    ]
    if not scored or len(scored) < min(min_known, len(candidates)):
        return None
    best = sorted(idx for _, idx in sorted(scored)[:size])
    return [candidates[i] for i in best]


SpotifyFactory = Callable[[User], SpotifyClient]


class PlaylistService:
    def __init__(
        self,
        session: AsyncSession,
        user: User,
        spotify: SpotifyClient,
        *,
        catalog: Catalog | None = None,
        http: httpx.AsyncClient | None = None,
        spotify_factory: SpotifyFactory | None = None,
    ) -> None:
        self.session = session
        self.user = user
        self.spotify = spotify
        self.catalog = catalog
        self._http = http
        self._spotify_factory = spotify_factory
        # songs considered for an Upbeat/Chill filter that had no audio features; callers
        # queue them for analysis so the next refresh can rank them
        self.missing_features: list[int] = []

    # -- song selection ---------------------------------------------------------------------
    async def songs_for(
        self, params: PlaylistParams, now: datetime | None = None
    ) -> list[TrackRef]:
        now = now or utcnow()
        start = now - timedelta(milliseconds=params.timespan_ms)
        scope = self.user.userid if params.source == "PERSONAL" else None
        handlers: dict[str, Callable[[], Awaitable[list[TrackRef]]]] = {
            "TOP": lambda: self._top(params, start, now, scope),
            "COLLABORATIVE": lambda: self._collaborative(params, start, now),
            "RECOMMENDATIONS": lambda: self._recommendations(start, now, scope),
            "REDISCOVER": lambda: self._rediscover(start, now, scope),
        }
        return await handlers[params.mode]()

    async def _refs(self, songids: list[int]) -> list[TrackRef]:
        refs = await track_refs(self.session, self.catalog, songids)
        return [refs[s] for s in songids if s in refs]

    async def _top(
        self, params: PlaylistParams, start: datetime, end: datetime, scope: int | None
    ) -> list[TrackRef]:
        ranked = await top.top_songs(self.session, start, end, scope, limit=SONGS_CONSIDERED)
        songids = [r.id for r in ranked]
        target = TARGETS.get(params.filtering)
        if target is None:
            return await self._refs(songids[:PLAYLIST_ITEMS])
        by_id = await track_refs(self.session, self.catalog, songids)
        candidates = [by_id[s] for s in songids if s in by_id]
        features = await self.features_for(songids, candidates)
        self.missing_features = [s for s in songids if s in by_id and by_id[s].uri not in features]
        picked = pick_closest(candidates, features, target)
        if picked is None:
            log.info("no audio features available, using plain TOP order")
            return candidates[:PLAYLIST_ITEMS]
        return picked

    async def features_for(
        self, songids: list[int], refs: list[TrackRef]
    ) -> dict[str, dict[str, Any]]:
        """``{track uri: features}``: local analysis first (app.audio), then Spotify."""
        out: dict[str, dict[str, Any]] = {}
        rows = await self.session.execute(
            select(Song.songid, Song.uri).where(Song.songid.in_(songids))
        )
        uri_by_id: dict[int, str] = {sid: uri for sid, uri in rows}
        try:
            from app.audio.store import features_for_songs  # type: ignore[import-not-found]
        except ImportError:
            features_for_songs = None
        if features_for_songs is not None:
            try:
                local = await features_for_songs(self.session, songids)
            except Exception:  # noqa: BLE001 - optional provider must never break playlists
                log.exception("local audio features lookup failed")
                local = {}
            for sid, feats in local.items():
                if sid in uri_by_id and feats:
                    out[uri_by_id[sid]] = feats
        missing = [r.uri for r in refs if r.uri not in out]
        for start in range(0, len(missing), 100):
            batch = missing[start : start + 100]
            try:
                feats = await self.spotify.audio_features(batch)
            except SpotifyError as e:
                log.info("Spotify audio-features unavailable (%s)", e.status)
                break
            for uri, f in zip(batch, feats, strict=False):
                if f:
                    out[uri] = f
        return out

    async def _rediscover(
        self, start: datetime, end: datetime, scope: int | None
    ) -> list[TrackRef]:
        ranked = await top.forgotten_songs(self.session, start, end, scope, limit=PLAYLIST_ITEMS)
        return await self._refs([r.id for r in ranked])

    async def _recommendations(
        self, start: datetime, end: datetime, scope: int | None
    ) -> list[TrackRef]:
        songs = await top.top_songs(self.session, start, end, scope, limit=2)
        artists = await top.top_artists(self.session, start, end, scope, limit=3)
        seed_tracks = [r.uri for r in await self._refs([s.id for s in songs])]
        artist_rows = await load_artists(self.session, [a.id for a in artists])
        seed_artists = [artist_rows[a.id].uri for a in artists if a.id in artist_rows]
        if not seed_tracks and not seed_artists:
            return []
        try:
            tracks = await self.spotify.recommendations(
                [id_from_uri(u) for u in seed_artists],
                [id_from_uri(u) for u in seed_tracks],
                limit=PLAYLIST_ITEMS,
            )
        except SpotifyError as e:
            if e.status not in (403, 404, 410):
                raise
            log.info("recommendations unavailable (%s), falling back to REDISCOVER", e.status)
            return await self._rediscover(start, end, scope)
        return [track_ref_from_spotify(t) for t in tracks if t and t.get("uri")]

    async def _collaborative(
        self, params: PlaylistParams, start: datetime, end: datetime
    ) -> list[TrackRef]:
        uris = [f"spotify:user:{u}" for u in params.with_user]
        others = (
            (
                await self.session.execute(
                    select(User).where(
                        User.uri.in_(uris),
                        User.allow_public_display.is_(True),
                        User.userid != self.user.userid,
                    )
                )
            )
            .scalars()
            .all()
            if uris
            else []
        )
        totals: dict[str, float] = {}
        refs: dict[str, TrackRef] = {}
        for member in [self.user, *others]:
            for uri, score in (await self._member_ranks(member, start, end, refs)).items():
                totals[uri] = totals.get(uri, 0.0) + score
        best = sorted(totals, key=lambda u: (-totals[u], u))[:COLLAB_ITEMS]
        return [refs[u] for u in best]

    async def _member_ranks(
        self, member: User, start: datetime, end: datetime, refs: dict[str, TrackRef]
    ) -> dict[str, float]:
        """Legacy scoring: rank scores descending from ``COLLAB_LENGTH`` for liked songs and
        for most played songs; total = 0.5 * like + 0.5 * play."""
        spotify = self.spotify if member.userid == self.user.userid else self._client_for(member)
        like: dict[str, int] = {}
        score = COLLAB_LENGTH
        for page_no in range(COLLAB_LENGTH // 2 // 50):
            try:
                page = await spotify.liked_tracks(offset=50 * page_no, limit=50)
            except SpotifyError as e:
                log.warning("liked tracks of user %s unavailable: %s", member.userid, e)
                break
            for item in page.get("items") or []:
                track = item.get("track")
                if track and track.get("uri") and track["uri"] not in like:
                    like[track["uri"]] = score
                    score -= 1
                    refs.setdefault(track["uri"], track_ref_from_spotify(track))
            if not page.get("next"):
                break
        ranked = await top.top_songs(
            self.session, start, end, member.userid, limit=COLLAB_LENGTH // 2
        )
        play: dict[str, int] = {}
        score = COLLAB_LENGTH
        for ref in await self._refs([r.id for r in ranked]):
            play[ref.uri] = score
            score -= 1
            refs.setdefault(ref.uri, ref)
        return {u: 0.5 * like.get(u, 0) + 0.5 * play.get(u, 0) for u in like.keys() | play.keys()}

    def _client_for(self, member: User) -> SpotifyClient:
        if self._spotify_factory is not None:
            return self._spotify_factory(member)
        return spotify_for_user(member, self.session, self._http or self.spotify.http)

    # -- playlist rows ----------------------------------------------------------------------
    async def preview(self, params: PlaylistParams) -> list[TrackRef]:
        return await self.songs_for(params)

    async def create(self, params: PlaylistParams) -> Playlist:
        songs = await self.songs_for(params)
        created = await self.spotify.create_playlist(
            params.name, public=True, description=self._description(params)
        )
        row = Playlist(
            userid=self.user.userid,
            parameters=params.model_dump(mode="json"),
            uri=created["uri"],
            active=True,
            created=utcnow(),
            last_update=utcnow(),
        )
        self.session.add(row)
        await self.session.flush()
        await self._fill(row, params, songs)
        return row

    async def refresh(self, row: Playlist) -> bool:
        """Regenerate the songs; deactivates the row if the playlist is gone on Spotify."""
        if not row.active:
            return False
        params = parse_params(row.parameters or {})
        if params is None:
            log.warning("playlist %s has invalid parameters, deactivating", row.playlistid)
            row.active = False
            await self.session.commit()
            return False
        mine = await self.spotify.my_playlists()
        if not any(p and p.get("uri") == row.uri for p in mine):
            log.info("playlist %s no longer exists on Spotify, deactivating", row.playlistid)
            row.active = False
            await self.session.commit()
            return False
        await self._fill(row, params, await self.songs_for(params))
        return True

    async def deactivate(self, row: Playlist) -> None:
        row.active = False
        await self.session.commit()

    async def _fill(self, row: Playlist, params: PlaylistParams, songs: list[TrackRef]) -> None:
        await self.spotify.replace_playlist_items(row.uri, [s.uri for s in songs])
        row.last_update = utcnow()
        await self.session.commit()
        try:
            await self.spotify.change_playlist_details(
                row.uri, description=self._description(params)
            )
        except SpotifyError as e:  # cosmetic only
            log.info("could not update playlist description: %s", e)

    @staticmethod
    def _description(params: PlaylistParams) -> str:
        stamp = f"Created by 365 days of rewind. Last update: {utcnow():%Y-%m-%d}"
        return f"{params.description} · {stamp}" if params.description else stamp


async def user_playlists(session: AsyncSession, userid: int) -> list[PlaylistOut]:
    rows = await session.execute(
        select(Playlist)
        .where(Playlist.userid == userid)
        .order_by(Playlist.active.desc(), Playlist.created.desc())
    )
    return [out for row in rows.scalars() if (out := playlist_out(row)) is not None]


async def due_playlists(session: AsyncSession, now: datetime | None = None) -> list[Playlist]:
    now = now or utcnow()
    rows = await session.execute(select(Playlist).where(Playlist.active.is_(True)))
    out = []
    for row in rows.scalars():
        params = parse_params(row.parameters or {})
        if params is not None and is_due(params, row.last_update, now):
            out.append(row)
    return out
