"""Query parameters shared by the read-side routers (stats, rewind, social, artists)."""

from typing import Annotated

from fastapi import Depends, Query

from app.api.deps import RedisDep, SpotifyDep
from app.api.errors import invalid
from app.services.artwork import SafeCatalog
from app.services.timeutil import InvalidTimezone, zone

Limit = Annotated[int, Query(ge=1, le=50)]
Offset = Annotated[int, Query(ge=0)]


def get_tz(
    tz: Annotated[str, Query(description="IANA time zone, e.g. Europe/Berlin")] = "UTC",
) -> str:
    try:
        zone(tz)
    except InvalidTimezone:
        raise invalid("query", "tz", f"Unknown time zone {tz!r}") from None
    return tz


TzDep = Annotated[str, Depends(get_tz)]


async def get_artwork(redis: RedisDep, spotify: SpotifyDep) -> SafeCatalog:
    return SafeCatalog(redis, spotify)


ArtworkDep = Annotated[SafeCatalog, Depends(get_artwork)]
