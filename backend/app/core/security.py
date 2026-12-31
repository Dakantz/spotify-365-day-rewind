"""JWT session tokens."""

from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import get_settings

ALGORITHM = "HS256"


def create_token(user_id: int) -> str:
    s = get_settings()
    now = datetime.now(UTC)
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(days=s.jwt_ttl_days)}
    return jwt.encode(payload, s.jwt_secret, algorithm=ALGORITHM)


def decode_token(token: str) -> int | None:
    """Return the user id, or None if the token is invalid/expired.

    Tokens issued by the legacy backend (payload ``{"uid": .., "email": .., "name": ..}``,
    no expiry) are still accepted so existing sessions survive the migration.
    """
    try:
        payload = jwt.decode(
            token, get_settings().jwt_secret, algorithms=[ALGORITHM], options={"require": []}
        )
    except jwt.PyJWTError:
        return None
    raw = payload.get("sub", payload.get("uid"))
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None
