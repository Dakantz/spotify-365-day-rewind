"""Prisma baseline: the schema the legacy Node/Prisma backend created.

Runs ``prisma/reference.sql`` (output of ``prisma migrate diff --from-empty``) on an empty
database. On a database that was already created by Prisma the tables exist and this step is
a no-op, so ``alembic upgrade head`` is safe on both.

Revision ID: 0001
Revises:
Create Date: 2026-12-31
"""

from collections.abc import Sequence
from pathlib import Path

import sqlalchemy as sa

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

REFERENCE_SQL = Path(__file__).resolve().parents[2] / "prisma" / "reference.sql"
TABLES = ["playlists", "plays", "songs", "albums", "artistgenres", "genres", "artists", "users"]


def upgrade() -> None:
    bind = op.get_bind()
    if sa.inspect(bind).has_table("users"):
        return  # database created by Prisma: adopt as-is
    for statement in REFERENCE_SQL.read_text().split(";"):
        lines = [ln for ln in statement.splitlines() if not ln.strip().startswith("--")]
        sql = "\n".join(lines).strip()
        if sql:
            op.execute(sql)


def downgrade() -> None:
    for table in TABLES:
        op.execute(f'DROP TABLE IF EXISTS "{table}" CASCADE')
