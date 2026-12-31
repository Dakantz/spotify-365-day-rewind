"""SQLAlchemy models.

These mirror ``prisma/schema.prisma`` *exactly* (table names, column names, types, defaults,
constraint names) so the new backend can run against a database created by the old Prisma
backend and vice versa. ``tests/test_schema_compat.py`` enforces this against
``prisma/reference.sql`` (generated with ``prisma migrate diff``).

Extra tables added by the new backend (``audio_features``) live in their own modules and
are created by later Alembic migrations; they never alter the legacy tables.
"""

from app.models.audio import AudioFeatures
from app.models.base import Base
from app.models.music import Album, Artist, ArtistGenre, Genre, Song
from app.models.user import Play, Playlist, User

__all__ = [
    "Album",
    "Artist",
    "ArtistGenre",
    "AudioFeatures",
    "Base",
    "Genre",
    "Play",
    "Playlist",
    "Song",
    "User",
]
