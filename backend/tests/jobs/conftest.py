"""Fixtures for job/write-side tests: a respx-mocked Spotify, a recording mailer and arq ctx."""

from collections.abc import AsyncIterator, Iterator
from email.message import EmailMessage
from typing import Any

import httpx
import pytest
import respx

from app.core.redis import get_redis
from app.services.mailer import Mailer

API = "https://api.spotify.com/v1"
ACCOUNTS = "https://accounts.spotify.com"


class RecordingMailer(Mailer):
    def __init__(self) -> None:
        super().__init__()
        self.sent: list[EmailMessage] = []

    async def deliver(self, msg: EmailMessage) -> None:
        await super().deliver(msg)  # SMTP_HOST is empty in tests: only logs
        self.sent.append(msg)

    def html(self, index: int = -1) -> str:
        part = self.sent[index].get_body(("html",))
        assert part is not None
        return part.get_content()


@pytest.fixture
def spotify_api() -> Iterator[respx.MockRouter]:
    with respx.mock(base_url=API, assert_all_called=False) as router:
        yield router


@pytest.fixture
def mailer() -> RecordingMailer:
    return RecordingMailer()


@pytest.fixture
async def ctx(mailer: RecordingMailer) -> AsyncIterator[dict[str, Any]]:
    async with httpx.AsyncClient(timeout=5) as http:
        yield {"http": http, "redis": await get_redis(), "mailer": mailer}


# -- Spotify object builders -------------------------------------------------------------------
def sp_artist(n: int, **kw: Any) -> dict[str, Any]:
    return {
        "id": f"artist{n}",
        "uri": f"spotify:artist:artist{n}",
        "name": f"Artist {n}",
        "type": "artist",
        **kw,
    }


def sp_album(n: int, artist: int) -> dict[str, Any]:
    return {
        "id": f"album{n}",
        "uri": f"spotify:album:album{n}",
        "name": f"Album {n}",
        "images": [{"url": f"https://img/album{n}-640.jpg", "width": 640, "height": 640}],
        "artists": [sp_artist(artist)],
    }


def sp_track(n: int, artist: int = 1, album: int | None = None, **kw: Any) -> dict[str, Any]:
    return {
        "id": f"track{n}",
        "uri": f"spotify:track:track{n}",
        "name": f"Track {n}",
        "duration_ms": 200_000 + n,
        "explicit": n % 2 == 0,
        "preview_url": None,
        "artists": [sp_artist(artist)],
        "album": sp_album(album if album is not None else n, artist),
        "is_local": False,
        **kw,
    }


def play_item(track: dict[str, Any], played_at: str) -> dict[str, Any]:
    return {"track": track, "played_at": played_at}


def artist_full(n: int, genres: list[str]) -> dict[str, Any]:
    return sp_artist(
        n,
        genres=genres,
        images=[{"url": f"https://img/artist{n}.jpg", "width": 640, "height": 640}],
    )


def recently_played_page(
    items: list[dict[str, Any]], *, next_: bool = False, before: str | None = None
) -> dict[str, Any]:
    return {
        "items": items,
        "next": "https://api.spotify.com/v1/me/player/recently-played?x" if next_ else None,
        "cursors": {"before": before, "after": None} if before else None,
        "limit": 50,
    }


def token_response(access: str = "new-token", refresh: str | None = None) -> httpx.Response:
    body: dict[str, Any] = {"access_token": access, "token_type": "Bearer", "expires_in": 3600}
    if refresh:
        body["refresh_token"] = refresh
    return httpx.Response(200, json=body)
