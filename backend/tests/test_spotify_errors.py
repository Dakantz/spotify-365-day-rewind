"""Spotify outages surface as SpotifyError / 503, never as unhandled 500s."""

import httpx
import pytest
import respx

from app.spotify import SpotifyClient, SpotifyError
from tests.conftest import auth_headers


@respx.mock
async def test_transport_error_becomes_spotify_error() -> None:
    respx.get("https://api.spotify.com/v1/me").mock(side_effect=httpx.ConnectError("down"))
    async with SpotifyClient("t") as client:
        with pytest.raises(SpotifyError) as exc:
            await client.me()
    assert exc.value.status == 503


@respx.mock
async def test_playlist_preview_with_spotify_down_is_not_a_500(client, factory) -> None:
    respx.route(host="api.spotify.com").mock(side_effect=httpx.ConnectError("down"))
    user = await factory.user()
    song = await factory.song()
    from datetime import datetime, timedelta

    await factory.plays(user, song, [datetime.now() - timedelta(hours=i) for i in range(1, 4)])
    resp = await client.post(
        "/api/playlists/preview",
        json={"name": "x", "timespan_ms": 30 * 864e5, "filtering": "TOP_UPBEAT"},
        headers=auth_headers(user),
    )
    assert resp.status_code in (200, 503)
    resp = await client.post(
        "/api/playlists",
        json={"name": "x", "timespan_ms": 30 * 864e5},
        headers=auth_headers(user),
    )
    assert resp.status_code == 503
    assert resp.json()["code"] == "spotify_unavailable"
