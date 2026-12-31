"""The Alembic-managed schema must match what Prisma generates from prisma/schema.prisma."""

import asyncpg
import pytest

from tests.conftest import PG_ADMIN, _recreate_db

REF = "rewind_prisma_ref"
QUERY_COLUMNS = """
SELECT table_name, column_name, data_type, is_nullable, column_default, datetime_precision
FROM information_schema.columns WHERE table_schema='public' AND table_name <> 'alembic_version'
ORDER BY table_name, column_name
"""
QUERY_CONSTRAINTS = """
SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid)
FROM pg_constraint WHERE connamespace = 'public'::regnamespace ORDER BY 1, 2
"""
QUERY_INDEXES = """
SELECT tablename, indexname, indexdef FROM pg_indexes WHERE schemaname='public'
AND tablename <> 'alembic_version' ORDER BY 1, 2
"""


async def _snapshot(dsn: str, tables: set[str] | None = None) -> dict[str, list[tuple]]:
    conn = await asyncpg.connect(dsn)
    try:
        out = {}
        for name, q in [
            ("cols", QUERY_COLUMNS),
            ("cons", QUERY_CONSTRAINTS),
            ("idx", QUERY_INDEXES),
        ]:
            rows = [tuple(r) for r in await conn.fetch(q)]
            if tables is not None:
                rows = [r for r in rows if r[0] in tables]
            out[name] = rows
        return out
    finally:
        await conn.close()


@pytest.fixture(scope="module")
async def prisma_db() -> str:
    from pathlib import Path

    await _recreate_db(REF)
    dsn = PG_ADMIN.rsplit("/", 1)[0] + f"/{REF}"
    sql = (Path(__file__).resolve().parents[1] / "prisma" / "reference.sql").read_text()
    conn = await asyncpg.connect(dsn)
    try:
        await conn.execute(sql)
    finally:
        await conn.close()
    return dsn


async def test_legacy_tables_identical_to_prisma(prisma_db: str) -> None:
    from app.core.config import get_settings

    ours_dsn = get_settings().database_url
    ref = await _snapshot(prisma_db)
    prisma_tables = {r[0] for r in ref["cols"]}
    ours = await _snapshot(ours_dsn, prisma_tables)
    assert ours == ref


async def test_models_match_prisma_tables(prisma_db: str) -> None:
    """SQLAlchemy metadata itself (not only the migration) agrees with Prisma's DDL."""
    from sqlalchemy import inspect
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.models import Base

    engine = create_async_engine(prisma_db.replace("postgresql://", "postgresql+asyncpg://"))
    async with engine.connect() as conn:

        def check(sync_conn):  # type: ignore[no-untyped-def]
            insp = inspect(sync_conn)
            for table in Base.metadata.sorted_tables:
                if not insp.has_table(table.name):
                    continue  # new tables added after the Prisma era
                db_cols = {c["name"] for c in insp.get_columns(table.name)}
                assert db_cols == {c.name for c in table.columns}, table.name
                for col in table.columns:
                    db_col = next(c for c in insp.get_columns(table.name) if c["name"] == col.name)
                    assert db_col["nullable"] == col.nullable, (table.name, col.name)

        await conn.run_sync(check)
    await engine.dispose()


async def test_no_pending_autogenerate_diff() -> None:
    """Models and migrations agree: `alembic revision --autogenerate` would be empty."""
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.core.config import get_settings
    from app.models import Base

    engine = create_async_engine(get_settings().async_database_url)
    async with engine.connect() as conn:

        def diff(sync_conn):  # type: ignore[no-untyped-def]
            ctx = MigrationContext.configure(sync_conn, opts={"compare_type": True})
            return compare_metadata(ctx, Base.metadata)

        changes = await conn.run_sync(diff)
    await engine.dispose()
    assert changes == []
