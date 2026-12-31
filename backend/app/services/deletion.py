"""Account deletion (job side)."""

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Play, Playlist, User
from app.services import top


async def delete_user(session: AsyncSession, user: User) -> top.Totals:
    """Remove the user's plays, playlists and the user row. Catalog rows (songs, artists, …)
    are shared between users and stay. Returns the lifetime totals for the goodbye mail."""
    lifetime = await top.totals(session, userid=user.userid)
    await session.execute(delete(Play).where(Play.userid == user.userid))
    await session.execute(delete(Playlist).where(Playlist.userid == user.userid))
    await session.execute(delete(User).where(User.userid == user.userid))
    await session.commit()
    return lifetime
