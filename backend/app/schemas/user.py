from datetime import datetime

from pydantic import Field

from app.schemas.common import Model


class Me(Model):
    id: str  # spotify user id
    name: str
    email: str
    image_url: str | None = None
    report_weekly: bool
    report_monthly: bool
    allow_public_display: bool
    first_play: datetime | None
    total_plays: int


class MeUpdate(Model):
    """Partial update: omit a field to leave it unchanged (``null`` is rejected)."""

    report_weekly: bool = Field(default=None, json_schema_extra=lambda s: s.pop("default"))  # type: ignore[assignment]
    report_monthly: bool = Field(default=None, json_schema_extra=lambda s: s.pop("default"))  # type: ignore[assignment]
    allow_public_display: bool = Field(default=None, json_schema_extra=lambda s: s.pop("default"))  # type: ignore[assignment]


class LoginUrl(Model):
    url: str
    state: str


class CallbackRequest(Model):
    code: str
    redirect_uri: str


class AuthResponse(Model):
    token: str
    user: Me
