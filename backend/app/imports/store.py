"""Transient import state in Redis, shared by the API container and the worker container.

Keys (``{id}`` is a random hex id):

* ``import:{id}`` – hash with the status (see :class:`app.schemas.imports.ImportStatus`), 7 days
* ``import:{id}:data`` – gzip-compressed JSON ``{"kind", "records"}`` for the worker, 24 h;
  deleted once the import finished
* ``imports:{userid}`` – list of the user's import ids, newest first (max 20), 7 days
"""

import gzip
import json
import secrets
from datetime import UTC, datetime
from typing import Any

from redis.asyncio import Redis

from app.imports.parse import ParseResult, Record

STATUS_TTL = 7 * 24 * 3600
DATA_TTL = 24 * 3600
MAX_LISTED = 20

INT_FIELDS = (
    "userid",
    "entries",
    "plays",
    "skipped_short",
    "skipped_non_music",
    "skipped_invalid",
    "duplicates",
    "tracks_total",
    "tracks_resolved",
    "tracks_unresolved",
    "lookups_done",
    "plays_processed",
    "plays_imported",
    "plays_existing",
    "plays_unresolved",
)
JSON_FIELDS = ("files", "ignored_files")


def status_key(import_id: str) -> str:
    return f"import:{import_id}"


def data_key(import_id: str) -> str:
    return f"import:{import_id}:data"


def user_key(userid: int) -> str:
    return f"imports:{userid}"


def now_iso() -> str:
    return datetime.now(UTC).replace(tzinfo=None).isoformat(timespec="seconds")


def _ms_iso(ms: int | None) -> str:
    if ms is None:
        return ""
    return datetime.fromtimestamp(ms / 1000, UTC).replace(tzinfo=None).isoformat()


def encode_records(kind: str, records: list[Record]) -> bytes:
    payload = json.dumps({"kind": kind, "records": records}, separators=(",", ":"))
    return gzip.compress(payload.encode(), compresslevel=6)


def decode_records(blob: bytes) -> tuple[str, list[Record]]:
    doc = json.loads(gzip.decompress(blob))
    return doc["kind"], [tuple(r) for r in doc["records"]]  # type: ignore[misc]


def _serialize(fields: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in fields.items():
        if k in JSON_FIELDS:
            out[k] = json.dumps(v)
        elif v is None:
            out[k] = ""
        else:
            out[k] = str(v)
    return out


def deserialize(raw: dict[bytes | str, bytes | str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in raw.items():
        key = k.decode() if isinstance(k, bytes) else k
        val = v.decode() if isinstance(v, bytes) else v
        if key in INT_FIELDS:
            out[key] = int(val or 0)
        elif key in JSON_FIELDS:
            out[key] = json.loads(val or "[]")
        else:
            out[key] = val or None
    return out


async def create(
    redis: Redis, userid: int, parsed: ParseResult | None, *, error: str | None = None
) -> str:
    """Store a new import (status + payload) and return its id. With ``error`` the import is
    recorded as failed right away (nothing to queue)."""
    import_id = secrets.token_hex(8)
    now = now_iso()
    fields: dict[str, Any] = {
        "id": import_id,
        "userid": userid,
        "state": "failed" if error else "queued",
        "error": error,
        "created_at": now,
        "updated_at": now,
        "finished_at": now if error else None,
    }
    if parsed is not None:
        fields |= {
            "kind": parsed.kind,
            "files": parsed.files,
            "ignored_files": parsed.ignored_files,
            "entries": parsed.entries,
            "plays": len(parsed.records),
            "skipped_short": parsed.skipped_short,
            "skipped_non_music": parsed.skipped_non_music,
            "skipped_invalid": parsed.skipped_invalid,
            "duplicates": parsed.duplicates,
            "first_play": _ms_iso(parsed.first_ts),
            "last_play": _ms_iso(parsed.last_ts),
        }
    async with redis.pipeline(transaction=True) as pipe:
        pipe.hset(status_key(import_id), mapping=_serialize(fields))
        pipe.expire(status_key(import_id), STATUS_TTL)
        if parsed is not None and not error and parsed.kind:
            pipe.set(data_key(import_id), encode_records(parsed.kind, parsed.records), ex=DATA_TTL)
        pipe.lpush(user_key(userid), import_id)
        pipe.ltrim(user_key(userid), 0, MAX_LISTED - 1)
        pipe.expire(user_key(userid), STATUS_TTL)
        await pipe.execute()
    return import_id


async def get(redis: Redis, import_id: str) -> dict[str, Any] | None:
    raw = await redis.hgetall(status_key(import_id))
    return deserialize(raw) if raw else None


async def list_for_user(redis: Redis, userid: int) -> list[dict[str, Any]]:
    ids = [
        i.decode() if isinstance(i, bytes) else i
        for i in await redis.lrange(user_key(userid), 0, -1)
    ]
    out = []
    for import_id in ids:
        status = await get(redis, import_id)
        if status is not None and status.get("userid") == userid:
            out.append(status)
    return out


async def update(redis: Redis, import_id: str, **fields: Any) -> None:
    fields["updated_at"] = now_iso()
    if fields.get("state") in ("done", "failed"):
        fields["finished_at"] = fields["updated_at"]
    await redis.hset(status_key(import_id), mapping=_serialize(fields))


async def load_records(redis: Redis, import_id: str) -> tuple[str, list[Record]] | None:
    blob = await redis.get(data_key(import_id))
    return decode_records(blob) if blob else None


async def drop_records(redis: Redis, import_id: str) -> None:
    await redis.delete(data_key(import_id))
