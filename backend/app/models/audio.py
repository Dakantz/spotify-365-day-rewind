"""Derived audio features (new table, not part of the legacy Prisma schema).

Filled by the ``analyze_song`` / ``analyze_pending`` jobs (``app/audio/tasks.py``), either from
Spotify's ``/audio-features`` (when the app still has access) or by analysing a 30 s preview.
"""

from datetime import datetime

from sqlalchemy import REAL, ForeignKey, Index, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Timestamp3


class AudioFeatures(Base):
    __tablename__ = "audio_features"
    __table_args__ = (Index("audio_features_status_idx", "status"),)

    songid: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("songs.songid", ondelete="CASCADE", onupdate="CASCADE"),
        primary_key=True,
    )
    energy: Mapped[float | None] = mapped_column(REAL)
    danceability: Mapped[float | None] = mapped_column(REAL)
    acousticness: Mapped[float | None] = mapped_column(REAL)
    instrumentalness: Mapped[float | None] = mapped_column(REAL)
    valence: Mapped[float | None] = mapped_column(REAL)
    tempo: Mapped[float | None] = mapped_column(REAL)
    source: Mapped[str | None] = mapped_column(Text)  # spotify | deezer_isrc | deezer_search
    status: Mapped[str] = mapped_column(Text)  # ok | no_preview | error
    analyzed_at: Mapped[datetime] = mapped_column(Timestamp3)
