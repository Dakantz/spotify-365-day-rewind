"""Fixtures for the full-history import: export-file builders and a respx-mocked Spotify."""

import io
import json
import re
import zipfile
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest
import respx

from tests.jobs.conftest import artist_full, sp_track


def ext(ts: str, uri: str | None, ms: int = 200_000, **kw: Any) -> dict[str, Any]:
    """One extended streaming history entry (Streaming_History_Audio_*.json)."""
    n = (uri or "x").rsplit(":", 1)[-1]
    entry: dict[str, Any] = {
        "ts": ts,
        "platform": "linux",
        "ms_played": ms,
        "conn_country": "DE",
        "master_metadata_track_name": f"Name {n}" if uri else None,
        "master_metadata_album_artist_name": f"Artist of {n}" if uri else None,
        "master_metadata_album_album_name": f"Album of {n}" if uri else None,
        "spotify_track_uri": uri,
        "episode_name": None,
        "episode_show_name": None,
        "spotify_episode_uri": None,
        "audiobook_title": None,
        "audiobook_uri": None,
        "reason_start": "trackdone",
        "reason_end": "trackdone",
        "shuffle": False,
        "skipped": False,
        "offline": False,
        "offline_timestamp": None,
        "incognito_mode": False,
    }
    entry.update(kw)
    return entry


def basic(end: str, artist: str, track: str, ms: int = 200_000) -> dict[str, Any]:
    """One account-data streaming history entry (StreamingHistory_music_*.json)."""
    return {"endTime": end, "artistName": artist, "trackName": track, "msPlayed": ms}


def as_json(entries: list[dict[str, Any]]) -> bytes:
    return json.dumps(entries).encode()


def make_zip(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return buf.getvalue()


def track_obj(
    n: int, *, artist: int = 1, name: str | None = None, artist_name: str | None = None
) -> dict[str, Any]:
    t = sp_track(n, artist=artist)
    if name:
        t["name"] = name
    if artist_name:
        t["artists"][0]["name"] = artist_name
    return t


class SpotifyStub:
    """Dispatches every request to api/accounts.spotify.com to the first matching handler.

    Artists always resolve (no genres), the token endpoint fails (``invalid_grant``) unless a
    test registers it, everything else 404s. ``calls`` records the request paths.
    """

    def __init__(self) -> None:
        self.handlers: list[tuple[str, re.Pattern[str], Callable[..., httpx.Response]]] = []
        self.calls: list[httpx.Request] = []
        self.on(
            "GET",
            r"/v1/artists/artist(\d+)",
            lambda r, n: httpx.Response(200, json=artist_full(int(n), [])),
        )

    def on(self, method: str, path_regex: str, handler: Callable[..., httpx.Response]) -> None:
        self.handlers.insert(0, (method, re.compile(path_regex + "$"), handler))

    def paths(self, prefix: str = "") -> list[str]:
        return [c.url.path for c in self.calls if c.url.path.startswith(prefix)]

    def tracks(self, tracks: dict[str, dict[str, Any]]) -> None:
        """``GET /tracks/{id}`` answering from ``tracks`` (keyed by id), 404 otherwise."""

        def handler(request: httpx.Request, tid: str) -> httpx.Response:
            if tid in tracks:
                return httpx.Response(200, json=tracks[tid])
            return httpx.Response(404, json={"error": {"status": 404, "message": "not found"}})

        self.on("GET", r"/v1/tracks/(\w+)", handler)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        for method, rx, handler in self.handlers:
            m = rx.match(request.url.path)
            if m and method == request.method:
                return handler(request, *m.groups())
        if request.url.host == "accounts.spotify.com":
            return httpx.Response(400, json={"error": "invalid_grant"})
        return httpx.Response(404, json={"error": {"status": 404, "message": "not mocked"}})


@pytest.fixture(autouse=True)
def spotify() -> Iterator[SpotifyStub]:
    stub = SpotifyStub()
    with respx.mock(assert_all_called=False) as router:
        router.route(host="api.spotify.com").mock(side_effect=stub)
        router.route(host="accounts.spotify.com").mock(side_effect=stub)
        yield stub
