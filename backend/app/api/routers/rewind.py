"""``/api/rewind`` — the story ("Spotify Wrapped"-style) view."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentUser, SessionDep
from app.api.params import ArtworkDep, TzDep
from app.schemas.rewind import Rewind, RewindPeriods
from app.services import rewind
from app.services.stats import Window
from app.services.timeutil import naive_utc, today

router = APIRouter()


@router.get("/years")
async def years(session: SessionDep, user: CurrentUser, tz: TzDep) -> RewindPeriods:
    return await rewind.years(session, user.userid, tz)


@router.get("")
async def get_rewind(
    session: SessionDep,
    user: CurrentUser,
    catalog: ArtworkDep,
    tz: TzDep,
    year: Annotated[int | None, Query(ge=2000, le=2100)] = None,
    from_: Annotated[datetime | None, Query(alias="from")] = None,
    to: Annotated[datetime | None, Query()] = None,
) -> Rewind:
    """``?year=`` (local calendar year in ``tz``) or ``?from=&to=``; default: the current year."""
    if year is None and from_ is not None and to is not None:
        start, end = naive_utc(from_), naive_utc(to)
        if start >= end:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "`from` must be before `to`")
        w, title = Window(start, end, user.userid, tz), "Your rewind"
    else:
        year = year or today(tz).year
        w, title = rewind.year_window(user.userid, year, tz), f"Your {year} rewind"
    return await rewind.build(session, user, w, catalog, title=title)
