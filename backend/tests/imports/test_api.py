"""``/api/me/imports`` endpoints."""

import httpx
import pytest

from app.core.redis import get_redis
from app.imports import store, uploads
from app.jobs import names
from tests.api.conftest import queued
from tests.conftest import auth_headers
from tests.factories import Factory
from tests.imports.conftest import as_json, basic, ext, make_zip

URL = "/api/me/imports"
AUDIO = as_json(
    [
        ext("2024-01-01T10:00:00Z", "spotify:track:a"),
        ext("2024-01-01T10:05:00Z", "spotify:track:b", ms=1000),
        ext("2024-01-01T10:09:00Z", "spotify:track:c"),
    ]
)


def zip_upload(members: dict[str, bytes], name: str = "my_spotify_data.zip") -> list:
    return [("files", (name, make_zip(members), "application/zip"))]


async def test_requires_login(client: httpx.AsyncClient) -> None:
    assert (await client.get(URL)).status_code == 401
    r = await client.post(URL, files=[("files", ("a.json", b"[]", "application/json"))])
    assert r.status_code == 401


async def test_upload_zip_queues_job_and_reports_status(
    client: httpx.AsyncClient, factory: Factory
) -> None:
    alice = await factory.user()
    h = auth_headers(alice)
    r = await client.post(
        URL,
        headers=h,
        files=zip_upload(
            {"Spotify Extended Streaming History/Streaming_History_Audio_2024.json": AUDIO}
        ),
    )
    assert r.status_code == 202, r.text
    body = r.json()
    assert body["state"] == "queued" and body["kind"] == "extended"
    assert (body["entries"], body["plays"], body["skipped_short"]) == (3, 2, 1)
    assert body["files"] == ["Spotify Extended Streaming History/Streaming_History_Audio_2024.json"]
    assert (
        body["first_play"] == "2024-01-01T10:00:00" and body["last_play"] == "2024-01-01T10:09:00"
    )
    assert body["progress"] == 0.0
    assert await queued(names.IMPORT_HISTORY) == [(body["id"],)]

    listed = await client.get(URL, headers=h)
    assert [i["id"] for i in listed.json()] == [body["id"]]
    one = await client.get(f"{URL}/{body['id']}", headers=h)
    assert one.status_code == 200 and one.json()["id"] == body["id"]

    # someone else's import is invisible
    bob = auth_headers(await factory.user("Bob"))
    assert (await client.get(f"{URL}/{body['id']}", headers=bob)).status_code == 404
    assert (await client.get(URL, headers=bob)).json() == []
    assert (await client.get(f"{URL}/doesnotexist", headers=h)).status_code == 404


async def test_multiple_json_files(client: httpx.AsyncClient, factory: Factory) -> None:
    h = auth_headers(await factory.user())
    files = [
        (
            "files",
            (
                "StreamingHistory_music_0.json",
                as_json([basic("2023-01-01 00:00", "A", "B")]),
                "application/json",
            ),
        ),
        (
            "files",
            (
                "StreamingHistory_music_1.json",
                as_json([basic("2023-01-02 00:00", "A", "C")]),
                "application/json",
            ),
        ),
        ("files", ("StreamingHistory_podcast_0.json", b"[]", "application/json")),
    ]
    r = await client.post(URL, headers=h, files=files)
    assert r.status_code == 202, r.text
    body = r.json()
    assert (body["kind"], body["plays"], body["state"]) == ("basic", 2, "queued")
    assert body["ignored_files"] == ["StreamingHistory_podcast_0.json"]


async def test_running_import_blocks_a_second_one(
    client: httpx.AsyncClient, factory: Factory
) -> None:
    h = auth_headers(await factory.user())
    files = zip_upload({"Streaming_History_Audio_0.json": AUDIO})
    assert (await client.post(URL, headers=h, files=files)).status_code == 202
    r = await client.post(URL, headers=h, files=files)
    assert r.status_code == 409
    # a job that stopped reporting (worker died / timed out) no longer blocks new uploads
    first = (await client.get(URL, headers=h)).json()[0]["id"]
    await (await get_redis()).hset(store.status_key(first), "updated_at", "2020-01-01T00:00:00")
    assert (await client.post(URL, headers=h, files=files)).status_code == 202


async def test_malformed_json_is_a_failed_import(
    client: httpx.AsyncClient, factory: Factory
) -> None:
    h = auth_headers(await factory.user())
    r = await client.post(
        URL,
        headers=h,
        files=[("files", ("Streaming_History_Audio_0.json", b"[{oops", "application/json"))],
    )
    assert r.status_code == 202
    body = r.json()
    assert body["state"] == "failed" and "invalid JSON" in body["error"]
    assert body["finished_at"] is not None
    assert await queued(names.IMPORT_HISTORY) == []


async def test_upload_without_plays_is_done_immediately(
    client: httpx.AsyncClient, factory: Factory
) -> None:
    h = auth_headers(await factory.user())
    short = as_json([ext("2024-01-01T10:00:00Z", "spotify:track:a", ms=100)])
    r = await client.post(
        URL, headers=h, files=zip_upload({"Streaming_History_Audio_0.json": short})
    )
    body = r.json()
    assert (body["state"], body["plays"], body["progress"]) == ("done", 0, 1.0)
    assert await queued(names.IMPORT_HISTORY) == []


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("notes.txt", b"hello"),
        ("data.json", b"not json at all"),
        ("fake.zip", b"just text"),
        ("picture.png", b"\x89PNG\r\n"),
    ],
)
async def test_rejects_other_file_types(
    client: httpx.AsyncClient, factory: Factory, name: str, content: bytes
) -> None:
    h = auth_headers(await factory.user())
    r = await client.post(
        URL, headers=h, files=[("files", (name, content, "application/octet-stream"))]
    )
    assert r.status_code == 415


async def test_requires_files_field(client: httpx.AsyncClient, factory: Factory) -> None:
    h = auth_headers(await factory.user())
    r = await client.post(URL, headers=h, data={"other": "x"})
    assert r.status_code == 422
    r = await client.post(URL, headers=h, files=[("wrong", ("a.json", b"[]", "application/json"))])
    assert r.status_code == 422


async def test_size_cap(client: httpx.AsyncClient, factory: Factory, monkeypatch) -> None:
    h = auth_headers(await factory.user())
    monkeypatch.setattr(uploads, "MAX_UPLOAD_BYTES", 100)
    big = as_json([ext("2024-01-01T10:00:00Z", "spotify:track:a")] * 3)
    r = await client.post(
        URL,
        headers=h,
        files=[("files", ("Streaming_History_Audio_0.json", big, "application/json"))],
    )
    assert r.status_code == 413
    # the Content-Length precheck rejects before parsing the body
    r = await client.post(
        URL,
        headers={
            **h,
            "Content-Length": str(400 * 1024 * 1024),
            "Content-Type": "multipart/form-data; boundary=x",
        },
        content=b"--x--",
    )
    assert r.status_code == 413


async def test_status_progress_while_running(client: httpx.AsyncClient, factory: Factory) -> None:
    alice = await factory.user()
    h = auth_headers(alice)
    r = await client.post(
        URL, headers=h, files=zip_upload({"Streaming_History_Audio_0.json": AUDIO})
    )
    import_id = r.json()["id"]
    await store.update(
        await get_redis(),
        import_id,
        state="importing",
        tracks_total=2,
        lookups_done=2,
        plays_processed=1,
    )
    body = (await client.get(f"{URL}/{import_id}", headers=h)).json()
    assert body["state"] == "importing" and body["progress"] == 0.75
