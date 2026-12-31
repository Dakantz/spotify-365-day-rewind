"""SQLAlchemy models.

These mirror ``prisma/schema.prisma`` *exactly* (table names, column names, types, defaults,
constraint names) so the new backend can run against a database created by the old Prisma
backend and vice versa. ``tests/test_schema_compat.py`` enforces this against
``prisma/reference.sql`` (generated with ``prisma migrate diff``).
"""

from app.models.base import Base
from app.models.music import Album, Artist, ArtistGenre, Genre, Song
from app.models.user import Play, Playlist, User

__all__ = ["Album", "Artist", "ArtistGenre", "Base", "Genre", "Play", "Playlist", "Song", "User"]
