"""API-test helpers.

Spotify is always mocked: every request to api.spotify.com / accounts.spotify.com goes through
:class:`FakeSpotify`, which answers registered routes and 404s everything else (so artwork
lookups fail fast and enrichment degrades to ``image_url=None``).
"""

from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest
import respx

from app.core.redis import get_redis
from tests.factories import Factory
from tests.seed import World, seed_world

Handler = httpx.Response | Callable[[httpx.Request], httpx.Response]


class FakeSpotify:
    def __init__(self) -> None:
        self.routes: dict[tuple[str, str], Handler] = {}
        self.calls: list[httpx.Request] = []

    def on(self, method: str, url: str, handler: Handler | None = None, **json: Any) -> None:
        """Register ``METHOD https://host/path`` -> response (or ``json=``/``status=`` shortcut)."""
        if handler is None:
            status = json.pop("status", 200)
            handler = httpx.Response(status, json=json.pop("json", None))
        self.routes[(method.upper(), url)] = handler

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        key = (request.method, str(request.url.copy_with(query=None)))
        handler = self.routes.get(key)
        if handler is None:
            return httpx.Response(404, json={"error": {"status": 404, "message": "not mocked"}})
        return handler(request) if callable(handler) else handler


@pytest.fixture(autouse=True)
def spotify() -> Iterator[FakeSpotify]:
    fake = FakeSpotify()
    with respx.mock(assert_all_called=False) as router:
        router.route(host="api.spotify.com").mock(side_effect=fake)
        router.route(host="accounts.spotify.com").mock(side_effect=fake)
        yield fake


@pytest.fixture
async def world(factory: Factory) -> World:
    return await seed_world(factory)


async def queued(function: str) -> list[tuple]:
    """Args of the arq jobs currently queued for ``function``."""
    redis = await get_redis()
    return [tuple(j.args) for j in await redis.queued_jobs() if j.function == function]
