from datetime import datetime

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
    report_weekly: bool | None = None
    report_monthly: bool | None = None
    allow_public_display: bool | None = None


class LoginUrl(Model):
    url: str
    state: str


class CallbackRequest(Model):
    code: str
    redirect_uri: str


class AuthResponse(Model):
    token: str
    user: Me
