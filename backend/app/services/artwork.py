"""Best-effort artwork: a :class:`Catalog` that never fails a request."""

import logging
from typing import Any

from app.spotify.catalog import Catalog

log = logging.getLogger(__name__)


class SafeCatalog(Catalog):
    """Falls back to cache-only lookups (missing art -> ``image_url=None``) when Spotify fails."""

    async def lookup(self, uris: list[str], *, fetch: bool = True) -> dict[str, dict[str, Any]]:
        try:
            return await super().lookup(uris, fetch=fetch)
        except Exception as e:  # noqa: BLE001 - artwork must never break a stats response
            log.warning("artwork lookup failed, serving cached art only: %s", e)
            return await super().lookup(uris, fetch=False)
