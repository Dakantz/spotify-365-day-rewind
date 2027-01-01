"""``/api/artists/search`` — artists known to the database."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, SessionDep
from app.api.params import ArtworkDep, Limit
from app.schemas.common import ArtistRef
from app.services import artists

router = APIRouter()


@router.get("/search")
async def search_artists(
    session: SessionDep,
    user: CurrentUser,
    catalog: ArtworkDep,
    q: Annotated[str, Query(min_length=1, max_length=100)],
    limit: Limit = 10,
) -> list[ArtistRef]:
    return await artists.search(session, q, catalog, limit=limit)
