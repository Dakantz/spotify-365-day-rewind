"""Find and download a ~30 s preview clip for a song.

Resolution order:

1. ``preview_url`` on the Spotify track object (often ``null`` for newer apps),
2. Deezer by ISRC (``external_ids.isrc`` on the Spotify track) – exact recording match,
3. Deezer search by artist + title, picking the closest title/duration match.

Deezer's public API needs no key (rate limit ~50 requests / 5 s per IP). Its preview URLs are
signed and expire after a while, so download right after resolving. Clips are only held in
memory for analysis and never stored.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass
from typing import Any

import httpx

log = logging.getLogger(__name__)

DEEZER_API = "https://api.deezer.com"
MAX_PREVIEW_BYTES = 3_000_000  # 30 s at 320 kbit/s is ~1.2 MB; anything bigger is suspicious


@dataclass(frozen=True, slots=True)
class Preview:
    url: str
    source: str  # "spotify" | "deezer_isrc" | "deezer_search"


def _strip_suffixes(s: str) -> str:
    """Drop '(feat. ...)', '[Live]', ' - Remastered 2011' etc."""
    s = re.sub(r"\s*[\(\[].*?[\)\]]", "", s)
    return re.sub(r"\s+-\s+.*$", "", s).strip() or s


def _norm(s: str) -> str:
    """Lowercase, strip accents and suffixes, collapse punctuation (for fuzzy matching)."""
    s = unicodedata.normalize("NFKD", _strip_suffixes(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


async def _deezer_get(http: httpx.AsyncClient, path: str, **params: Any) -> dict[str, Any] | None:
    try:
        resp = await http.get(f"{DEEZER_API}{path}", params=params or None, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except (httpx.HTTPError, ValueError) as e:
        log.info("deezer %s failed: %s", path, e)
        return None
    if not isinstance(data, dict) or "error" in data:  # Deezer reports errors with HTTP 200
        return None
    return data


async def deezer_by_isrc(http: httpx.AsyncClient, isrc: str) -> str | None:
    data = await _deezer_get(http, f"/track/isrc:{isrc}")
    return (data or {}).get("preview") or None


async def deezer_search(
    http: httpx.AsyncClient, artist: str, title: str, duration_ms: int | None = None
) -> str | None:
    # Spotify titles carry suffixes like " - Remastered 2011" / "(feat. X)" that Deezer's
    # strict field search won't match: search for the cleaned title, then a loose query.
    clean = _strip_suffixes(title)
    candidates: list[dict[str, Any]] = []
    for query in (f'artist:"{artist}" track:"{clean}"', f"{artist} {clean}"):
        data = await _deezer_get(http, "/search", q=query, limit=10)
        candidates = [c for c in (data or {}).get("data", []) if c.get("preview")]
        if candidates:
            break
    if not candidates:
        return None
    want_title, want_artist = _norm(title), _norm(artist)

    def score(c: dict[str, Any]) -> float:
        s = 0.0
        if _norm(c.get("title", "")) == want_title:
            s += 2
        if _norm((c.get("artist") or {}).get("name", "")) == want_artist:
            s += 2
        if duration_ms and c.get("duration"):
            s -= min(abs(c["duration"] - duration_ms / 1000) / 10, 2)
        return s

    best = max(candidates, key=score)
    if score(best) < 2:  # neither title nor artist matched: don't analyse a random song
        return None
    return best["preview"]


async def resolve_preview(
    http: httpx.AsyncClient,
    *,
    spotify_track: dict[str, Any] | None,
    artist: str,
    title: str,
    duration_ms: int | None = None,
) -> Preview | None:
    """Return the best available preview clip URL for a song, or ``None``."""
    if spotify_track:
        if url := spotify_track.get("preview_url"):
            return Preview(url, "spotify")
        if (isrc := (spotify_track.get("external_ids") or {}).get("isrc")) and (
            url := await deezer_by_isrc(http, isrc)
        ):
            return Preview(url, "deezer_isrc")
    if url := await deezer_search(http, artist, title, duration_ms):
        return Preview(url, "deezer_search")
    return None


async def download_preview(
    http: httpx.AsyncClient, url: str, max_bytes: int = MAX_PREVIEW_BYTES
) -> bytes:
    """Download a preview into memory (size-capped). Raises ``httpx.HTTPError``/``ValueError``."""
    buf = bytearray()
    async with http.stream("GET", url, timeout=20, follow_redirects=True) as resp:
        resp.raise_for_status()
        async for chunk in resp.aiter_bytes():
            buf.extend(chunk)
            if len(buf) > max_bytes:
                raise ValueError("preview larger than expected")
    return bytes(buf)
