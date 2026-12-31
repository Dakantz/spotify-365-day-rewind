"""audio_features: derived per-song audio features (new table, legacy tables untouched).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "audio_features",
        sa.Column("songid", sa.Integer(), nullable=False),
        sa.Column("energy", sa.REAL(), nullable=True),
        sa.Column("danceability", sa.REAL(), nullable=True),
        sa.Column("acousticness", sa.REAL(), nullable=True),
        sa.Column("instrumentalness", sa.REAL(), nullable=True),
        sa.Column("valence", sa.REAL(), nullable=True),
        sa.Column("tempo", sa.REAL(), nullable=True),
        sa.Column("source", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("analyzed_at", postgresql.TIMESTAMP(timezone=False, precision=3), nullable=False),
        sa.ForeignKeyConstraint(
            ["songid"], ["songs.songid"], name="audio_features_songid_fkey",
            ondelete="CASCADE", onupdate="CASCADE",
        ),
        sa.PrimaryKeyConstraint("songid", name="audio_features_pkey"),
    )
    op.create_index("audio_features_status_idx", "audio_features", ["status"])


def downgrade() -> None:
    op.drop_index("audio_features_status_idx", table_name="audio_features")
    op.drop_table("audio_features")
