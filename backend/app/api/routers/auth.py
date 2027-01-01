"""``/api/auth/*`` — Spotify OAuth login."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import HttpDep, RedisDep, SessionDep
from app.api.errors import errors
from app.schemas.user import AuthResponse, CallbackRequest, LoginUrl
from app.services import accounts

router = APIRouter()


@router.get("/login")
async def login(redis: RedisDep, redirect_uri: Annotated[str, Query(min_length=1)]) -> LoginUrl:
    return await accounts.login_url(redis, redirect_uri)


@router.post("/callback", responses=errors(400))
async def callback(
    body: CallbackRequest, session: SessionDep, redis: RedisDep, http: HttpDep
) -> AuthResponse:
    try:
        return await accounts.callback(session, redis, http, body.code, body.redirect_uri)
    except accounts.LoginError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Spotify login failed") from None
