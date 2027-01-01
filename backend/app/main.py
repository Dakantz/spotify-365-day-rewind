"""FastAPI application factory."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from app.api.errors import AUTHED_ERRORS, SPOTIFY_ERRORS
from app.api.routers import artists, auth, health, me, playlists, rewind, social, stats
from app.core.config import get_settings
from app.core.db import dispose_engine
from app.core.redis import close_redis
from app.spotify import SpotifyError


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    if get_settings().jwt_secret in ("", "change-me"):
        logging.getLogger(__name__).warning("JWT_SECRET is not set - sessions are forgeable!")
    app.state.http = httpx.AsyncClient(timeout=20)
    yield
    await app.state.http.aclose()
    await close_redis()
    await dispose_engine()


def operation_id(route: APIRoute) -> str:
    """OpenAPI operationId = the route function name in camelCase (``top_tracks`` ->
    ``topTracks``), so generated clients get readable, stable names."""
    head, *rest = route.name.split("_")
    return head + "".join(part.title() for part in rest)


def create_app() -> FastAPI:
    logging.basicConfig(level=logging.INFO)
    app = FastAPI(
        title="365 days of rewind",
        version="2.0.0",
        lifespan=lifespan,
        generate_unique_id_function=operation_id,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(SpotifyError)
    async def spotify_error(_: Request, exc: SpotifyError) -> JSONResponse:
        """Upstream Spotify failures are not our 500s: surface them as 502/503 with a clear text."""
        logging.getLogger("app.spotify").warning("%s", exc)
        if exc.status in (401, 403):
            return JSONResponse(
                {
                    "detail": "Spotify rejected the request. Try logging in again.",
                    "code": "spotify_auth",
                },
                status_code=502,
            )
        return JSONResponse(
            {
                "detail": "Spotify could not be reached. Please try again in a moment.",
                "code": "spotify_unavailable",
            },
            status_code=503 if exc.status in (429, 503) or exc.status >= 500 else 502,
        )

    api = "/api"
    authed = AUTHED_ERRORS
    app.include_router(health.router, prefix=api, tags=["health"])
    app.include_router(auth.router, prefix=f"{api}/auth", tags=["auth"], responses=SPOTIFY_ERRORS)
    app.include_router(me.router, prefix=f"{api}/me", tags=["me"], responses=authed)
    app.include_router(stats.router, prefix=f"{api}/stats", tags=["stats"], responses=authed)
    app.include_router(rewind.router, prefix=f"{api}/rewind", tags=["rewind"], responses=authed)
    app.include_router(social.router, prefix=api, tags=["social"], responses=authed)
    app.include_router(artists.router, prefix=f"{api}/artists", tags=["artists"], responses=authed)
    app.include_router(
        playlists.router, prefix=f"{api}/playlists", tags=["playlists"], responses=authed
    )
    return app


app = create_app()
