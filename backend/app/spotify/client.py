"""Thin async Spotify Web API client.

Only per-id lookups are used for tracks/artists (the batch endpoints are not available to
every app tier since the 2026 Web API changes); callers that need many items should go through
:class:`app.spotify.catalog.Catalog`, which caches and bounds concurrency.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from app.core.config import get_settings

log = logging.getLogger(__name__)

TokenRefresher = Callable[[], Awaitable[str]]


class SpotifyError(Exception):
    def __init__(self, status: int, message: str = "") -> None:
        super().__init__(f"Spotify API error {status}: {message}")
        self.status = status


def id_from_uri(uri: str) -> str:
    """``spotify:track:abc`` -> ``abc``; plain ids pass through."""
    return uri.split(":")[-1]


class SpotifyClient:
    MAX_RETRIES = 4

    def __init__(
        self,
        token: str,
        *,
        http: httpx.AsyncClient | None = None,
        on_unauthorized: TokenRefresher | None = None,
        concurrency: int = 8,
    ) -> None:
        self.token = token
        self.base_url = get_settings().spotify_api_url
        self._http = http
        self._owns_http = http is None
        self._on_unauthorized = on_unauthorized
        self._sem = asyncio.Semaphore(concurrency)

    # -- plumbing ---------------------------------------------------------------------------
    @property
    def http(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(timeout=20)
        return self._http

    async def aclose(self) -> None:
        if self._owns_http and self._http is not None:
            await self._http.aclose()
            self._http = None

    async def __aenter__(self) -> "SpotifyClient":
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def request(
        self, method: str, path: str, *, params: dict[str, Any] | None = None, json: Any = None
    ) -> Any:
        refreshed = False
        for attempt in range(self.MAX_RETRIES + 1):
            try:
                async with self._sem:
                    resp = await self.http.request(
                        method,
                        self.base_url + path,
                        params={k: v for k, v in (params or {}).items() if v is not None},
                        json=json,
                        headers={"Authorization": f"Bearer {self.token}"},
                    )
            except httpx.TransportError as e:
                if attempt < self.MAX_RETRIES and isinstance(e, httpx.TimeoutException):
                    await asyncio.sleep(0.5 * 2**attempt)
                    continue
                raise SpotifyError(503, f"Spotify unreachable: {e!r}") from e
            if resp.status_code == 429 and attempt < self.MAX_RETRIES:
                delay = float(resp.headers.get("Retry-After", "1")) + 0.5
                log.info("Spotify rate limit hit, sleeping %.1fs", delay)
                await asyncio.sleep(delay)
                continue
            if resp.status_code == 401 and self._on_unauthorized and not refreshed:
                self.token = await self._on_unauthorized()
                refreshed = True
                continue
            if resp.status_code >= 500 and attempt < self.MAX_RETRIES:
                await asyncio.sleep(0.5 * 2**attempt)
                continue
            if (resp.status_code == 204 or not resp.content) and resp.is_success:
                return None
            if not resp.is_success:
                raise SpotifyError(resp.status_code, resp.text[:300])
            return resp.json()
        raise SpotifyError(429, "retries exhausted")

    async def get(self, path: str, **params: Any) -> Any:
        return await self.request("GET", path, params=params)

    # -- user -------------------------------------------------------------------------------
    async def me(self) -> dict[str, Any]:
        return await self.get("/me")

    async def currently_playing(self) -> dict[str, Any] | None:
        return await self.get("/me/player/currently-playing")

    async def recently_played(
        self, *, after: int | None = None, before: int | None = None, limit: int = 50
    ) -> dict[str, Any]:
        return await self.get("/me/player/recently-played", limit=limit, after=after, before=before)

    async def liked_tracks(self, *, offset: int = 0, limit: int = 50) -> dict[str, Any]:
        return await self.get("/me/tracks", offset=offset, limit=limit)

    async def my_playlists(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        offset = 0
        while True:
            page = await self.get("/me/playlists", limit=50, offset=offset)
            items.extend(page.get("items", []))
            if not page.get("next"):
                return items
            offset += 50

    # -- catalog (single lookups) -----------------------------------------------------------
    async def track(self, track_id: str) -> dict[str, Any]:
        return await self.get(f"/tracks/{id_from_uri(track_id)}")

    async def artist(self, artist_id: str) -> dict[str, Any]:
        return await self.get(f"/artists/{id_from_uri(artist_id)}")

    async def album(self, album_id: str) -> dict[str, Any]:
        return await self.get(f"/albums/{id_from_uri(album_id)}")

    async def search_tracks(self, query: str, *, limit: int = 5) -> list[dict[str, Any]]:
        """``GET /search?type=track`` (development-mode apps may request at most 10)."""
        data = await self.get("/search", q=query, type="track", limit=limit)
        return [t for t in ((data or {}).get("tracks") or {}).get("items") or [] if t]

    async def tracks(self, ids: list[str]) -> list[dict[str, Any] | None]:
        return await self._gather(self.track, ids)

    async def artists(self, ids: list[str]) -> list[dict[str, Any] | None]:
        return await self._gather(self.artist, ids)

    async def _gather(
        self, fn: Callable[[str], Awaitable[dict[str, Any]]], ids: list[str]
    ) -> list[dict[str, Any] | None]:
        async def one(i: str) -> dict[str, Any] | None:
            try:
                return await fn(i)
            except SpotifyError as e:
                log.warning("lookup %s failed: %s", i, e)
                return None

        return list(await asyncio.gather(*(one(i) for i in ids)))

    # -- optional / deprecated endpoints (may 403/404 depending on app tier) ----------------
    async def audio_features(self, ids: list[str]) -> list[dict[str, Any] | None]:
        data = await self.get("/audio-features", ids=",".join(id_from_uri(i) for i in ids[:100]))
        return data.get("audio_features", [])

    async def recommendations(
        self, seed_artists: list[str], seed_tracks: list[str], limit: int = 30
    ) -> list[dict[str, Any]]:
        data = await self.get(
            "/recommendations",
            seed_artists=",".join(seed_artists) or None,
            seed_tracks=",".join(seed_tracks) or None,
            limit=limit,
        )
        return data.get("tracks", [])

    # -- playlists --------------------------------------------------------------------------
    async def create_playlist(
        self, name: str, *, public: bool = False, description: str = ""
    ) -> dict[str, Any]:
        return await self.request(
            "POST",
            "/me/playlists",
            json={"name": name, "public": public, "description": description},
        )

    async def replace_playlist_items(self, playlist_id: str, uris: list[str]) -> None:
        pid = id_from_uri(playlist_id)
        await self.request("PUT", f"/playlists/{pid}/items", json={"uris": uris[:100]})
        for start in range(100, len(uris), 100):
            await self.request(
                "POST", f"/playlists/{pid}/items", json={"uris": uris[start : start + 100]}
            )

    async def change_playlist_details(self, playlist_id: str, **details: Any) -> None:
        await self.request("PUT", f"/playlists/{id_from_uri(playlist_id)}", json=details)
