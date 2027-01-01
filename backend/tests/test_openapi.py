"""The committed OpenAPI spec (frontend/openapi.json) must match the code, and stay clean
enough for the generated TypeScript client."""

from app.main import create_app
from scripts.export_openapi import DEFAULT_OUT, render


def test_committed_spec_is_up_to_date() -> None:
    assert DEFAULT_OUT.read_text() == render(), (
        "frontend/openapi.json is stale: run `uv run python -m scripts.export_openapi` "
        "and `npm run api:generate` in frontend/"
    )


def test_operation_ids_are_readable_and_unique() -> None:
    spec = create_app().openapi()
    ids = [op["operationId"] for item in spec["paths"].values() for op in item.values()]
    assert len(ids) == len(set(ids))
    assert all("_" not in i and i[0].islower() for i in ids), ids


def test_every_operation_has_a_typed_success_response() -> None:
    spec = create_app().openapi()
    for path, item in spec["paths"].items():
        for method, op in item.items():
            ok = [c for c in op["responses"] if c.startswith("2")]
            assert len(ok) == 1, (method, path)
            schema = op["responses"][ok[0]]["content"]["application/json"]["schema"]
            assert schema, f"{method} {path} has an untyped response"


def test_response_fields_with_defaults_are_required() -> None:
    schemas = create_app().openapi()["components"]["schemas"]
    assert "image_url" in schemas["TrackRef"]["required"]
    # request bodies keep optional fields optional
    assert "required" not in schemas["MeUpdate"]


async def test_manual_validation_errors_match_the_declared_422_schema(client, factory) -> None:
    from tests.conftest import auth_headers

    user = await factory.user()
    for url in (
        "/api/stats/summary?from=2026-02-01T00:00:00Z&to=2026-01-01T00:00:00Z",
        "/api/stats/summary?tz=Mars/Olympus",
    ):
        resp = await client.get(url, headers=auth_headers(user))
        assert resp.status_code == 422
        (error,) = resp.json()["detail"]  # HTTPValidationError: a list of ValidationError
        assert {"loc", "msg", "type"} <= error.keys()
