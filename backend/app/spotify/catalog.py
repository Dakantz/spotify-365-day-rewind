"""Artwork / metadata cache for Spotify catalog items.

The database (legacy Prisma schema) stores no images, so cover art and artist photos are cached
in Redis keyed by Spotify URI. The sync job warms the cache for free from the track objects it
already receives; misses are looked up one by one with bounded concurrency.
"""

import json
from typing import Any

from redis.asyncio import Redis

from app.spotify.client import SpotifyClient

TTL_SECONDS = 60 * 60 * 24 * 30


def _best_image(images: list[dict[str, Any]] | None) -> str | None:
    if not images:
        return None
    # Spotify orders largest first; pick the first that is >= 300px or else the largest.
    for img in images:
        if (img.get("width") or 0) <= 640:
            return img.get("url")
    return images[0].get("url")


def track_info(track: dict[str, Any]) -> dict[str, Any]:
    album = track.get("album") or {}
    return {
        "image_url": _best_image(album.get("images")),
        "preview_url": track.get("preview_url"),
        "album_uri": album.get("uri"),
        "isrc": (track.get("external_ids") or {}).get("isrc"),
    }


def artist_info(artist: dict[str, Any]) -> dict[str, Any]:
    return {"image_url": _best_image(artist.get("images")), "genres": artist.get("genres", [])}


class Catalog:
    def __init__(self, redis: Redis, spotify: SpotifyClient | None = None) -> None:
        self.redis = redis
        self.spotify = spotify

    @staticmethod
    def _key(uri: str) -> str:
        return f"catalog:{uri}"

    async def remember(self, uri: str, info: dict[str, Any]) -> None:
        await self.redis.set(self._key(uri), json.dumps(info), ex=TTL_SECONDS)

    async def remember_track(self, track: dict[str, Any]) -> None:
        if track.get("uri"):
            info = track_info(track)
            await self.remember(track["uri"], info)
            if info["album_uri"]:
                await self.remember(info["album_uri"], {"image_url": info["image_url"]})

    async def remember_artist(self, artist: dict[str, Any]) -> None:
        if artist.get("uri"):
            await self.remember(artist["uri"], artist_info(artist))

    async def lookup(self, uris: list[str], *, fetch: bool = True) -> dict[str, dict[str, Any]]:
        """Return ``{uri: info}`` for every uri found in cache (or fetched from Spotify)."""
        uris = list(dict.fromkeys(u for u in uris if u))
        if not uris:
            return {}
        cached = await self.redis.mget([self._key(u) for u in uris])
        out: dict[str, dict[str, Any]] = {}
        missing: list[str] = []
        for uri, raw in zip(uris, cached, strict=True):
            if raw:
                out[uri] = json.loads(raw)
            else:
                missing.append(uri)
        if missing and fetch and self.spotify is not None:
            out.update(await self._fetch(missing))
        return out

    async def _fetch(self, uris: list[str]) -> dict[str, dict[str, Any]]:
        assert self.spotify is not None
        out: dict[str, dict[str, Any]] = {}
        by_kind: dict[str, list[str]] = {}
        for uri in uris:
            by_kind.setdefault(uri.split(":")[1] if uri.count(":") >= 2 else "track", []).append(
                uri
            )
        for kind, group in by_kind.items():
            if kind == "track":
                for item in await self.spotify.tracks(group):
                    if item:
                        await self.remember_track(item)
                        out[item["uri"]] = track_info(item)
            elif kind == "artist":
                for item in await self.spotify.artists(group):
                    if item:
                        await self.remember_artist(item)
                        out[item["uri"]] = artist_info(item)
            elif kind == "album":
                for uri in group:
                    try:
                        album = await self.spotify.album(uri)
                    except Exception:  # noqa: BLE001 - artwork is best effort
                        continue
                    info = {"image_url": _best_image(album.get("images"))}
                    await self.remember(uri, info)
                    out[uri] = info
        return out
