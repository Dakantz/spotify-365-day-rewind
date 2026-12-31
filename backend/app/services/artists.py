"""Artist search over the artists known to the database."""

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Artist
from app.schemas.common import ArtistRef
from app.services.enrich import artist_refs
from app.services.social import like_escape
from app.spotify.catalog import Catalog


async def search(
    session: AsyncSession, q: str, catalog: Catalog | None, *, limit: int = 10
) -> list[ArtistRef]:
    """Case-insensitive name search; prefix matches first, then alphabetically. Artists stored
    more than once under the same uri (legacy data) are returned once."""
    needle = like_escape(q.strip())
    if not needle:
        return []
    first_id = func.min(Artist.artistid).label("artistid")
    name = func.min(Artist.name)
    rows = await session.execute(
        select(first_id)
        .where(Artist.name.ilike(f"%{needle}%", escape="\\"))
        .group_by(Artist.uri)
        .order_by(
            desc(func.bool_or(Artist.name.ilike(f"{needle}%", escape="\\"))),
            func.lower(name),
            first_id,
        )
        .limit(limit)
    )
    ids = list(rows.scalars())
    refs = await artist_refs(session, catalog, ids)
    return [refs[i] for i in ids]
