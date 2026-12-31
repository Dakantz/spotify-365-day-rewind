"""API side of the full-history import: validate the upload, parse it, queue the job."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import IO, Any

from arq.connections import ArqRedis
from fastapi import HTTPException, Request, UploadFile, status
from redis.asyncio import Redis
from starlette.datastructures import UploadFile as StarletteUploadFile

from app.imports import store
from app.imports.parse import ImportFormatError, is_zip, parse_uploads
from app.jobs import names
from app.models import User
from app.schemas.imports import ImportStatus

MAX_UPLOAD_BYTES = 300 * 1024 * 1024
MAX_FILES = 100
ACTIVE_STATES = ("queued", "resolving", "importing")
# a running import reports progress at least every few minutes; queued ones may wait longer
STALE_AFTER = timedelta(hours=6)


def _is_running(data: dict[str, Any]) -> bool:
    """Active and not stale: a job that died (timeout/crash) stops updating its status."""
    if data.get("state") not in ACTIVE_STATES:
        return False
    try:
        updated = datetime.fromisoformat(data.get("updated_at") or "")
    except ValueError:
        return False
    return datetime.now(UTC).replace(tzinfo=None) - updated < STALE_AFTER


def check_content_length(request: Request) -> None:
    """Reject oversized uploads before the multipart body is read."""
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_UPLOAD_BYTES + 1024 * 1024:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Upload is larger than 300 MB")


async def read_files(request: Request) -> list[UploadFile]:
    check_content_length(request)
    try:
        form = await request.form(max_files=MAX_FILES, max_fields=10)
    except HTTPException:
        raise
    except Exception as e:  # malformed multipart body
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Invalid upload") from e
    files = [f for f in form.getlist("files") if isinstance(f, StarletteUploadFile)]
    if not files:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Attach one or more files as `files`"
        )
    return files  # type: ignore[return-value]


def _size(fileobj: IO[bytes]) -> int:
    pos = fileobj.tell()
    fileobj.seek(0, 2)
    size = fileobj.tell()
    fileobj.seek(pos)
    return size


def _looks_like_json(head: bytes) -> bool:
    stripped = head.lstrip(b"\xef\xbb\xbf \t\r\n")
    return stripped[:1] in (b"[", b"{")


def validate_files(files: list[UploadFile]) -> None:
    """413 when the total exceeds the cap, 415 for anything but zip archives / JSON files."""
    total = 0
    for f in files:
        total += f.size if f.size is not None else _size(f.file)
        if total > MAX_UPLOAD_BYTES:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Upload is larger than 300 MB")
        head = f.file.read(64)
        f.file.seek(0)
        name = (f.filename or "").lower()
        if is_zip(head):
            continue
        if name.endswith(".json") and _looks_like_json(head):
            continue
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            f"Unsupported file {f.filename!r}: upload the export .zip or its .json files",
        )


async def start_import(redis: Redis, user: User, files: list[UploadFile]) -> ImportStatus:
    """Parse the upload (in a thread) and queue the import job.

    Content problems (invalid JSON, no history files) are reported as an import in state
    ``failed`` so the UI shows them like any other import outcome.
    """
    if any(_is_running(i) for i in await store.list_for_user(redis, user.userid)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An import is already running")
    validate_files(files)
    uploads = [(f.filename or "upload", f.file) for f in files]
    try:
        parsed = await asyncio.to_thread(parse_uploads, uploads)
    except ImportFormatError as e:
        import_id = await store.create(redis, user.userid, None, error=str(e))
    else:
        import_id = await store.create(redis, user.userid, parsed)
        if parsed.records:
            assert isinstance(redis, ArqRedis)
            await redis.enqueue_job(names.IMPORT_HISTORY, import_id, _job_id=f"import:{import_id}")
        else:  # nothing that counts as a play: finished already
            await store.update(redis, import_id, state="done")
    return await get_import(redis, user, import_id)


async def get_import(redis: Redis, user: User, import_id: str) -> ImportStatus:
    data = await store.get(redis, import_id)
    if data is None or data.get("userid") != user.userid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Import not found")
    return ImportStatus.model_validate(data)


async def list_imports(redis: Redis, user: User) -> list[ImportStatus]:
    return [ImportStatus.model_validate(d) for d in await store.list_for_user(redis, user.userid)]
