"""Playlist generator. ``PlaylistParams`` keeps the legacy JSON keys (camelCase included) so
rows written by the old backend into ``playlists.parameters`` load unchanged."""

from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import Model

PlaylistMode = Literal["TOP", "COLLABORATIVE", "RECOMMENDATIONS", "REDISCOVER"]
PlaylistFilter = Literal["TOP", "TOP_UPBEAT", "TOP_CHILL"]
RefreshInterval = Literal["DAILY", "WEEKLY", "MONTHLY", "NEVER"]
PlaylistSource = Literal["PERSONAL", "GLOBAL"]


class PlaylistParams(Model):
    name: str = Field(min_length=1, max_length=100)
    mode: PlaylistMode = "TOP"
    filtering: PlaylistFilter = "TOP"
    refreshEvery: RefreshInterval = "WEEKLY"  # noqa: N815 - legacy key
    timespan_ms: float = Field(gt=0)
    source: PlaylistSource = "PERSONAL"
    description: str | None = None
    with_user: list[str] = []  # spotify user ids (COLLABORATIVE)


class PlaylistOut(Model):
    id: int
    uri: str
    url: str  # open.spotify.com link
    params: PlaylistParams
    created: datetime
    last_update: datetime
    active: bool
