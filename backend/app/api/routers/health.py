from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import RedisDep, SessionDep

router = APIRouter()


@router.get("/health")
async def health(session: SessionDep, redis: RedisDep) -> dict[str, str]:
    await session.execute(text("SELECT 1"))
    await redis.ping()
    return {"status": "ok"}
