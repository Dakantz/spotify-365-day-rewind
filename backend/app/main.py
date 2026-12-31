"""FastAPI application factory."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routers import artists, auth, health, me, playlists, rewind, social, stats
from app.core.config import get_settings
from app.core.db import dispose_engine
from app.core.redis import close_redis


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    if get_settings().jwt_secret in ("", "change-me"):
        logging.getLogger(__name__).warning("JWT_SECRET is not set - sessions are forgeable!")
    app.state.http = httpx.AsyncClient(timeout=20)
    yield
    await app.state.http.aclose()
    await close_redis()
    await dispose_engine()


def create_app() -> FastAPI:
    logging.basicConfig(level=logging.INFO)
    app = FastAPI(title="365 days of rewind", version="2.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    api = "/api"
    app.include_router(health.router, prefix=api, tags=["health"])
    app.include_router(auth.router, prefix=f"{api}/auth", tags=["auth"])
    app.include_router(me.router, prefix=f"{api}/me", tags=["me"])
    app.include_router(stats.router, prefix=f"{api}/stats", tags=["stats"])
    app.include_router(rewind.router, prefix=f"{api}/rewind", tags=["rewind"])
    app.include_router(social.router, prefix=api, tags=["social"])
    app.include_router(artists.router, prefix=f"{api}/artists", tags=["artists"])
    app.include_router(playlists.router, prefix=f"{api}/playlists", tags=["playlists"])
    return app


app = create_app()
