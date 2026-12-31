"""Spotify accounts service (OAuth authorization-code flow)."""

import base64
from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.config import get_settings
from app.spotify.client import SpotifyError


class SpotifyAuth:
    def __init__(self, http: httpx.AsyncClient | None = None) -> None:
        s = get_settings()
        self.client_id = s.spotify_client_id
        self.client_secret = s.spotify_client_secret
        self.accounts_url = s.spotify_accounts_url
        self.scopes = s.spotify_scopes
        self._http = http

    def authorize_url(self, redirect_uri: str, state: str) -> str:
        query = {
            "client_id": self.client_id,
            "response_type": "code",
            "redirect_uri": redirect_uri,
            "scope": " ".join(self.scopes),
            "state": state,
        }
        return f"{self.accounts_url}/authorize?{urlencode(query)}"

    async def _token(self, data: dict[str, str]) -> dict[str, Any]:
        basic = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()
        http = self._http or httpx.AsyncClient(timeout=20)
        try:
            resp = await http.post(
                f"{self.accounts_url}/api/token",
                data=data,
                headers={"Authorization": f"Basic {basic}"},
            )
        except httpx.TransportError as e:
            raise SpotifyError(503, f"Spotify unreachable: {e!r}") from e
        finally:
            if self._http is None:
                await http.aclose()
        if not resp.is_success:
            raise SpotifyError(resp.status_code, resp.text[:300])
        return resp.json()

    async def exchange_code(self, code: str, redirect_uri: str) -> dict[str, Any]:
        return await self._token(
            {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri}
        )

    async def refresh(self, refresh_token: str) -> dict[str, Any]:
        return await self._token({"grant_type": "refresh_token", "refresh_token": refresh_token})
