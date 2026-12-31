"""Test harness: a real Postgres (TEST_DATABASE_URL) and Redis (TEST_REDIS_URL).

Defaults match the local dev services from docker-compose (postgres :5433, redis :6380).
The database is recreated and migrated with Alembic once per session; every test starts with
empty tables and an empty Redis db.
"""

import os

PG_ADMIN = os.environ.get("TEST_PG_ADMIN_URL", "postgresql://postgres@localhost:5433/postgres")
TEST_DB = os.environ.get("TEST_DB_NAME", "rewind_test")
os.environ["DATABASE_URL"] = PG_ADMIN.rsplit("/", 1)[0] + f"/{TEST_DB}"
os.environ["REDIS_URL"] = os.environ.get("TEST_REDIS_URL", "redis://localhost:6380/15")
os.environ.setdefault("JWT_SECRET", "test-secret-that-is-long-enough-for-hs256")
os.environ.setdefault("SPOTIFY_CLIENT_ID", "test-client")
os.environ.setdefault("SPOTIFY_CLIENT_SECRET", "test-secret")

from collections.abc import AsyncIterator  # noqa: E402
from pathlib import Path  # noqa: E402

import asyncpg  # noqa: E402
import httpx  # noqa: E402
import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from asgi_lifespan import LifespanManager  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from alembic import command  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.db import get_sessionmaker  # noqa: E402
from app.core.redis import get_redis  # noqa: E402
from app.core.security import create_token  # noqa: E402
from app.models import User  # noqa: E402
from tests.factories import Factory  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]


async def _recreate_db(name: str) -> None:
    conn = await asyncpg.connect(PG_ADMIN)
    try:
        await conn.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        await conn.execute(f'CREATE DATABASE "{name}"')
    finally:
        await conn.close()


def alembic_upgrade(url: str, revision: str = "head") -> None:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.attributes["url"] = url
    command.upgrade(cfg, revision)


@pytest.fixture(scope="session", autouse=True)
async def database() -> AsyncIterator[None]:
    get_settings.cache_clear()
    await _recreate_db(TEST_DB)
    import asyncio

    await asyncio.to_thread(alembic_upgrade, get_settings().async_database_url)
    yield


TABLES = "plays, playlists, artistgenres, songs, albums, genres, artists, users"


@pytest.fixture(autouse=True)
async def clean_state(database: None) -> AsyncIterator[None]:
    async with get_sessionmaker()() as s:
        extra = (
            await s.execute(
                text(
                    "SELECT string_agg(quote_ident(tablename), ', ') FROM pg_tables "
                    "WHERE schemaname='public' AND tablename <> 'alembic_version'"
                )
            )
        ).scalar_one()
        await s.execute(text(f"TRUNCATE {extra or TABLES} RESTART IDENTITY CASCADE"))
        await s.commit()
    redis = await get_redis()
    await redis.flushdb()
    yield


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    async with get_sessionmaker()() as s:
        yield s


@pytest.fixture
def factory(session: AsyncSession) -> Factory:
    return Factory(session)


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    from app.main import create_app

    app = create_app()
    async with LifespanManager(app) as manager:
        transport = httpx.ASGITransport(app=manager.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            yield c


def auth_headers(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_token(user.userid)}"}
