"""Documented error responses (all share :class:`ErrorResponse`) for the OpenAPI spec."""

from typing import Any

from fastapi.exceptions import RequestValidationError

from app.schemas.common import ErrorResponse

_DESCRIPTIONS = {
    400: "Bad request",
    401: "Not logged in",
    404: "Not found",
    409: "Conflicts with the current state",
    413: "Upload too large",
    415: "Unsupported file type",
    502: "Spotify rejected the request",
    503: "Spotify could not be reached",
}


def errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    """``responses=errors(404, 409)`` on a route or router."""
    return {code: {"model": ErrorResponse, "description": _DESCRIPTIONS[code]} for code in codes}


SPOTIFY_ERRORS = errors(502, 503)
AUTHED_ERRORS = errors(401, 502, 503)


def invalid(location: str, field: str, message: str) -> RequestValidationError:
    """A 422 with FastAPI's standard validation body (``HTTPValidationError``), for checks
    that span several parameters (e.g. ``from`` < ``to``), so every 422 has one shape."""
    return RequestValidationError(
        [{"type": "value_error", "loc": (location, field), "msg": message, "input": None}]
    )


VALIDATION_ERROR = {
    422: {
        "description": "Validation Error",
        "content": {
            "application/json": {"schema": {"$ref": "#/components/schemas/HTTPValidationError"}}
        },
    }
}
