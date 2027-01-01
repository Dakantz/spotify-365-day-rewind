from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import RedisDep, SessionDep
from app.schemas.common import Health

router = APIRouter()


@router.get("/health")
async def health(session: SessionDep, redis: RedisDep) -> Health:
    await session.execute(text("SELECT 1"))
    await redis.ping()
    return Health(status="ok")
