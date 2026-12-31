"""Read/write helpers for the ``audio_features`` table."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.audio.features import FEATURE_KEYS
from app.models.audio import AudioFeatures

COLUMNS = (*FEATURE_KEYS, "tempo")


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


async def features_for_songs(session: AsyncSession, songids: Iterable[int]) -> dict[int, dict]:
    """``{songid: {energy, danceability, acousticness, instrumentalness, valence, tempo}}``.

    Only songs with ``status == 'ok'`` are returned; callers should treat missing songs as
    "unknown" (e.g. keep them out of feature-based playlist filtering).
    """
    ids = list(set(songids))
    if not ids:
        return {}
    rows = await session.scalars(
        select(AudioFeatures).where(AudioFeatures.songid.in_(ids), AudioFeatures.status == "ok")
    )
    return {r.songid: {c: getattr(r, c) for c in COLUMNS} for r in rows}


async def save_features(
    session: AsyncSession,
    songid: int,
    *,
    status: str,
    source: str | None = None,
    features: dict[str, Any] | None = None,
) -> None:
    """Upsert the analysis result for one song."""
    values: dict[str, Any] = {c: (features or {}).get(c) for c in COLUMNS}
    values.update(songid=songid, status=status, source=source, analyzed_at=utcnow())
    stmt = insert(AudioFeatures).values(**values)
    stmt = stmt.on_conflict_do_update(
        index_elements=[AudioFeatures.songid],
        set_={k: stmt.excluded[k] for k in values if k != "songid"},
    )
    await session.execute(stmt)
