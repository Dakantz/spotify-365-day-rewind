import httpx
import pytest
import respx

from app.audio.preview import (
    DEEZER_API,
    Preview,
    _norm,
    deezer_search,
    download_preview,
    resolve_preview,
)

TRACK = {"name": "One More Time", "external_ids": {"isrc": "GBDUW0000053"}, "preview_url": None}


@pytest.fixture
async def http():
    async with httpx.AsyncClient() as c:
        yield c


def test_norm() -> None:
    assert _norm("Levitating (feat. DaBaby)") == "levitating"
    assert _norm("Holocene - Remastered 2011") == "holocene"
    assert _norm("Beyoncé") == "beyonce"


async def test_spotify_preview_wins(http: httpx.AsyncClient) -> None:
    with respx.mock(assert_all_called=False) as mock:
        isrc = mock.get(f"{DEEZER_API}/track/isrc:GBDUW0000053")
        p = await resolve_preview(
            http,
            spotify_track={**TRACK, "preview_url": "https://p.scdn.co/x.mp3"},
            artist="Daft Punk",
            title="One More Time",
        )
    assert p == Preview("https://p.scdn.co/x.mp3", "spotify")
    assert not isrc.called


@respx.mock
async def test_deezer_isrc(http: httpx.AsyncClient) -> None:
    respx.get(f"{DEEZER_API}/track/isrc:GBDUW0000053").respond(
        json={"id": 1, "preview": "https://cdnt-preview.dzcdn.net/a.mp3"}
    )
    p = await resolve_preview(http, spotify_track=TRACK, artist="Daft Punk", title="One More Time")
    assert p == Preview("https://cdnt-preview.dzcdn.net/a.mp3", "deezer_isrc")


@respx.mock
async def test_isrc_miss_falls_back_to_search(http: httpx.AsyncClient) -> None:
    # Deezer reports "not found" as HTTP 200 with an error body.
    respx.get(f"{DEEZER_API}/track/isrc:GBDUW0000053").respond(
        json={"error": {"type": "DataException", "message": "no data", "code": 800}}
    )
    search = respx.get(f"{DEEZER_API}/search").respond(
        json={
            "data": [
                {
                    "title": "One More Time (Live)",
                    "artist": {"name": "Someone Else"},
                    "duration": 400,
                    "preview": "https://x/wrong.mp3",
                },
                {
                    "title": "One More Time",
                    "artist": {"name": "Daft Punk"},
                    "duration": 320,
                    "preview": "https://x/right.mp3",
                },
            ]
        }
    )
    p = await resolve_preview(
        http, spotify_track=TRACK, artist="Daft Punk", title="One More Time", duration_ms=320_357
    )
    assert p == Preview("https://x/right.mp3", "deezer_search")
    assert 'artist:"Daft Punk"' in search.calls.last.request.url.params["q"]


@respx.mock
async def test_search_rejects_unrelated_results(http: httpx.AsyncClient) -> None:
    respx.get(f"{DEEZER_API}/search").respond(
        json={"data": [{"title": "Other", "artist": {"name": "Nobody"}, "preview": "https://x"}]}
    )
    assert await deezer_search(http, "Daft Punk", "One More Time") is None


@respx.mock
async def test_no_spotify_track_and_deezer_down(http: httpx.AsyncClient) -> None:
    respx.get(f"{DEEZER_API}/search").respond(503)
    assert await resolve_preview(http, spotify_track=None, artist="A", title="B") is None


@respx.mock
async def test_download_preview_caps_size(http: httpx.AsyncClient) -> None:
    respx.get("https://x/a.mp3").respond(content=b"x" * 100)
    assert await download_preview(http, "https://x/a.mp3") == b"x" * 100
    with pytest.raises(ValueError):
        await download_preview(http, "https://x/a.mp3", max_bytes=50)


@respx.mock
async def test_search_cleans_title_then_loosens(http: httpx.AsyncClient) -> None:
    route = respx.get(f"{DEEZER_API}/search").mock(
        side_effect=[
            httpx.Response(200, json={"data": []}),
            httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "title": "Another One Bites The Dust (Remastered 2011)",
                            "artist": {"name": "Queen"},
                            "preview": "https://x/q.mp3",
                        },
                    ]
                },
            ),
        ]
    )
    url = await deezer_search(http, "Queen", "Another One Bites The Dust - Remastered 2011")
    assert url == "https://x/q.mp3"
    queries = [c.request.url.params["q"] for c in route.calls]
    assert queries == [
        'artist:"Queen" track:"Another One Bites The Dust"',
        "Queen Another One Bites The Dust",
    ]
