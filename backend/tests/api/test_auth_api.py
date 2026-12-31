import base64
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.redis import get_redis
from app.core.security import create_token, decode_token
from app.models import User
from tests.api.conftest import FakeSpotify, queued
from tests.conftest import auth_headers
from tests.factories import Factory

TOKEN_URL = "https://accounts.spotify.com/api/token"
ME_URL = "https://api.spotify.com/v1/me"
PROFILE = {
    "id": "zoe",
    "uri": "spotify:user:zoe",
    "display_name": "Zoe",
    "email": "zoe@example.com",
    "images": [{"url": "https://img/zoe.jpg", "width": 300, "height": 300}],
}


async def test_login_url(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/auth/login", params={"redirect_uri": "http://localhost:5173/cb"})
    assert r.status_code == 200
    body = r.json()
    url = urlparse(body["url"])
    q = parse_qs(url.query)
    assert f"{url.scheme}://{url.netloc}{url.path}" == "https://accounts.spotify.com/authorize"
    assert q["client_id"] == ["test-client"] and q["response_type"] == ["code"]
    assert q["redirect_uri"] == ["http://localhost:5173/cb"] and q["state"] == [body["state"]]
    assert "user-read-recently-played" in q["scope"][0].split()
    redis = await get_redis()
    assert await redis.get(f"oauth_state:{body['state']}") == b"http://localhost:5173/cb"
    assert 0 < await redis.ttl(f"oauth_state:{body['state']}") <= 600
    other = await client.get("/api/auth/login", params={"redirect_uri": "x"})
    assert other.json()["state"] != body["state"]
    assert (await client.get("/api/auth/login")).status_code == 422


async def test_callback_creates_user_and_queues_import(
    client: httpx.AsyncClient, spotify: FakeSpotify, session: AsyncSession
) -> None:
    spotify.on("POST", TOKEN_URL, json={"access_token": "at-1", "refresh_token": "rt-1"})
    spotify.on("GET", ME_URL, json=PROFILE)
    r = await client.post("/api/auth/callback", json={"code": "c0de", "redirect_uri": "http://cb"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["user"] == {
        "id": "zoe",
        "name": "Zoe",
        "email": "zoe@example.com",
        "image_url": "https://img/zoe.jpg",
        "report_weekly": False,
        "report_monthly": False,
        "allow_public_display": False,
        "first_play": None,
        "total_plays": 0,
    }
    users = (await session.execute(select(User))).scalars().all()
    assert len(users) == 1
    u = users[0]
    assert (u.uri, u.token, u.refreshtoken, u.redirecturl) == (
        "spotify:user:zoe",
        "at-1",
        "rt-1",
        "http://cb",
    )
    assert decode_token(body["token"]) == u.userid
    assert await queued("init_user") == [(u.userid,)]

    token_req = next(c for c in spotify.calls if str(c.url) == TOKEN_URL)
    assert (
        token_req.headers["Authorization"]
        == "Basic " + base64.b64encode(b"test-client:test-secret").decode()
    )
    form = parse_qs(token_req.content.decode())
    assert form == {
        "grant_type": ["authorization_code"],
        "code": ["c0de"],
        "redirect_uri": ["http://cb"],
    }
    me_req = next(c for c in spotify.calls if str(c.url) == ME_URL)
    assert me_req.headers["Authorization"] == "Bearer at-1"

    me = await client.get("/api/me", headers={"Authorization": f"Bearer {body['token']}"})
    assert me.status_code == 200 and me.json()["id"] == "zoe"


async def test_callback_updates_existing_user(
    client: httpx.AsyncClient, spotify: FakeSpotify, factory: Factory, session: AsyncSession
) -> None:
    existing = await factory.user("Old", public=True)
    existing.uri = "spotify:user:zoe"
    await session.commit()
    spotify.on("POST", TOKEN_URL, json={"access_token": "at-2"})  # no new refresh token
    spotify.on("GET", ME_URL, json={**PROFILE, "images": []})
    r = await client.post("/api/auth/callback", json={"code": "c", "redirect_uri": "http://cb2"})
    assert r.status_code == 200
    assert r.json()["user"]["allow_public_display"] is True
    assert r.json()["user"]["image_url"] is None
    session.expire_all()
    users = (await session.execute(select(User))).scalars().all()
    assert [(u.userid, u.name, u.token, u.redirecturl) for u in users] == [
        (existing.userid, "Zoe", "at-2", "http://cb2")
    ]
    assert users[0].refreshtoken == existing.refreshtoken
    assert await queued("init_user") == [(existing.userid,)]


async def test_callback_rejects_bad_code(
    client: httpx.AsyncClient, spotify: FakeSpotify, session: AsyncSession
) -> None:
    spotify.on("POST", TOKEN_URL, json={"error": "invalid_grant"}, status=400)
    r = await client.post("/api/auth/callback", json={"code": "bad", "redirect_uri": "http://cb"})
    assert r.status_code == 400
    assert (await session.execute(select(User))).first() is None
    assert await queued("init_user") == []
    assert (await client.post("/api/auth/callback", json={"code": "x"})).status_code == 422


async def test_tokens(client: httpx.AsyncClient, factory: Factory) -> None:
    u = await factory.user("Leg")
    legacy = jwt.encode(
        {"uid": u.userid, "email": u.email, "name": u.name}, get_settings().jwt_secret, "HS256"
    )
    assert (await client.get("/api/me", headers={"Authorization": f"Bearer {legacy}"})).json()[
        "name"
    ] == "Leg"
    assert (await client.get("/api/me", headers=auth_headers(u))).status_code == 200
    for headers in (
        {},
        {"Authorization": "Bearer garbage"},
        {"Authorization": "Bearer " + jwt.encode({"sub": str(u.userid)}, "wrong", "HS256")},
        {"Authorization": f"Bearer {create_token(99999)}"},  # user doesn't exist
    ):
        assert (await client.get("/api/me", headers=headers)).status_code == 401


async def test_repeated_login_queues_one_import(
    client: httpx.AsyncClient, spotify: FakeSpotify
) -> None:
    spotify.on("POST", TOKEN_URL, json={"access_token": "at", "refresh_token": "rt"})
    spotify.on("GET", ME_URL, json=PROFILE)
    for _ in range(2):
        r = await client.post("/api/auth/callback", json={"code": "c", "redirect_uri": "http://cb"})
        assert r.status_code == 200
    assert len(await queued("init_user")) == 1
