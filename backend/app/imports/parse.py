"""Parse Spotify privacy-export files into compact play records.

Two formats exist (see ``docs/full-history.md``):

* **extended** – ``Streaming_History_Audio_*.json`` (older exports: ``endsong_*.json``), one
  entry per stream with ``ts`` (end time, UTC), ``ms_played`` and ``spotify_track_uri``.
* **basic** – the "Account data" package's ``StreamingHistory_music_*.json`` (older:
  ``StreamingHistory*.json``) with ``endTime`` (UTC, minute precision), ``artistName``,
  ``trackName`` and ``msPlayed`` but no URIs.

Everything here is synchronous, CPU-bound and side-effect free (it never writes to disk), so the
API runs it in a worker thread. Zip archives are read member by member with hard size limits;
member names are only matched, never used as paths.
"""

import json
import posixpath
import re
import zipfile
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import IO, Any, Literal

# A stream counts as a play once at least 30 s were listened to (Spotify's own threshold for
# counting a stream; also what Spotify Wrapped uses).
MIN_MS_PLAYED = 30_000

# Zip-bomb guards: per history file and in total (actual decompressed bytes, not the header's
# claims). Real extended exports are ~10-15 MB per file.
MAX_MEMBER_BYTES = 256 * 1024 * 1024
MAX_TOTAL_BYTES = 1024 * 1024 * 1024
MAX_ZIP_MEMBERS = 5_000

Kind = Literal["extended", "basic"]
# (end time as epoch ms, track uri | None, track name | None, artist name | None)
Record = tuple[int, str | None, str | None, str | None]

_EXTENDED_NAME = re.compile(r"^(streaming_history_audio_.*|endsong(_\d+)?)\.json$", re.I)
_BASIC_NAME = re.compile(r"^streaminghistory(_music)?_?\d*\.json$", re.I)
_IGNORED_NAME = re.compile(r"^(streaming_?history_(video|podcast)_.*)\.json$", re.I)


class ImportFormatError(ValueError):
    """The upload is not a (readable) Spotify streaming history export."""


@dataclass
class ParseResult:
    kind: Kind | None = None
    records: list[Record] = field(default_factory=list)
    files: list[str] = field(default_factory=list)  # history files that were used
    ignored_files: list[str] = field(default_factory=list)  # video/podcast/overlapping basic
    entries: int = 0  # entries read from the used files
    skipped_short: int = 0  # < MIN_MS_PLAYED
    skipped_non_music: int = 0  # podcast episodes, audiobooks, videos, unidentifiable
    skipped_invalid: int = 0  # entries without a parseable timestamp
    duplicates: int = 0  # identical entries (same end time + track) within the upload

    @property
    def first_ts(self) -> int | None:
        return min((r[0] for r in self.records), default=None)

    @property
    def last_ts(self) -> int | None:
        return max((r[0] for r in self.records), default=None)


def classify_name(name: str) -> Kind | Literal["ignored"] | None:
    """Kind of a history file by its base name; ``None`` for unrelated files."""
    base = posixpath.basename(name.replace("\\", "/"))
    if _IGNORED_NAME.match(base):
        return "ignored"
    if _EXTENDED_NAME.match(base):
        return "extended"
    if _BASIC_NAME.match(base):
        return "basic"
    return None


def is_zip(head: bytes) -> bool:
    return head.startswith(b"PK\x03\x04") or head.startswith(b"PK\x05\x06")


def parse_ts(value: Any) -> int | None:
    """``2023-05-01T12:34:56Z`` / ``2023-05-01 12:34`` (UTC) -> epoch milliseconds."""
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return int(dt.timestamp() * 1000)


def _load_entries(name: str, data: bytes) -> list[dict[str, Any]]:
    try:
        doc = json.loads(data)
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ImportFormatError(f"{name}: invalid JSON ({e})") from e
    if not isinstance(doc, list) or not all(isinstance(x, dict) for x in doc):
        raise ImportFormatError(f"{name}: expected a JSON list of streams")
    return doc


def _detect_kind(name: str, entries: list[dict[str, Any]]) -> Kind | None:
    if not entries:
        return None
    first = entries[0]
    if "ts" in first and ("ms_played" in first or "spotify_track_uri" in first):
        return "extended"
    if "endTime" in first and "msPlayed" in first:
        return "basic"
    raise ImportFormatError(f"{name}: not a Spotify streaming history file")


def _str(value: Any) -> str | None:
    return value.strip() or None if isinstance(value, str) else None


def _read_zip(fileobj: IO[bytes], label: str, budget: list[int]) -> Iterator[tuple[str, bytes]]:
    """Yield history members of a zip one at a time as ``(member name, bytes)``; ignored
    (video/podcast) members as ``(name, b"")``. Unrelated members are skipped silently."""
    try:
        zf = zipfile.ZipFile(fileobj)
    except zipfile.BadZipFile as e:
        raise ImportFormatError(f"{label}: not a valid zip archive") from e
    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_ZIP_MEMBERS:
            raise ImportFormatError(f"{label}: too many files in archive")
        for info in infos:
            kind = None if info.is_dir() else classify_name(info.filename)
            if kind is None:
                continue
            if kind == "ignored":
                yield info.filename, b""
                continue
            if info.file_size > MAX_MEMBER_BYTES:
                raise ImportFormatError(f"{info.filename}: file too large")
            try:
                with zf.open(info) as member:
                    data = member.read(MAX_MEMBER_BYTES + 1)  # never trust the header's size
            except (RuntimeError, zipfile.BadZipFile, NotImplementedError, OSError) as e:
                raise ImportFormatError(f"{info.filename}: cannot be read ({e})") from e
            if len(data) > MAX_MEMBER_BYTES:
                raise ImportFormatError(f"{info.filename}: file too large")
            budget[0] -= len(data)
            if budget[0] < 0:
                raise ImportFormatError(f"{label}: archive content too large")
            yield info.filename, data


def _iter_files(uploads: Sequence[tuple[str, IO[bytes]]]) -> Iterator[tuple[str, bytes]]:
    budget = [MAX_TOTAL_BYTES]
    for name, fileobj in uploads:
        head = fileobj.read(4)
        fileobj.seek(0)
        if is_zip(head):
            yield from _read_zip(fileobj, name, budget)
        elif classify_name(name) == "ignored":
            yield name, b""
        else:
            data = fileobj.read(MAX_MEMBER_BYTES + 1)
            if len(data) > MAX_MEMBER_BYTES:
                raise ImportFormatError(f"{name}: file too large")
            yield name, data


def _record(kind: Kind, entry: dict[str, Any], result: ParseResult) -> Record | None:
    if kind == "extended":
        ts = parse_ts(entry.get("ts"))
        ms = entry.get("ms_played")
        uri = _str(entry.get("spotify_track_uri"))
        track = _str(entry.get("master_metadata_track_name"))
        artist = _str(entry.get("master_metadata_album_artist_name"))
        is_other = any(
            entry.get(k) for k in ("spotify_episode_uri", "episode_name", "audiobook_uri")
        )
        if uri is not None and not uri.startswith("spotify:track:"):
            uri, is_other = None, True
    else:
        ts = parse_ts(entry.get("endTime"))
        ms = entry.get("msPlayed")
        uri, is_other = None, False
        track = _str(entry.get("trackName"))
        artist = _str(entry.get("artistName"))
    if ts is None:
        result.skipped_invalid += 1
        return None
    if is_other or (uri is None and not (track and artist)):
        result.skipped_non_music += 1
        return None
    if not isinstance(ms, int | float) or ms < MIN_MS_PLAYED:
        result.skipped_short += 1
        return None
    return (ts, uri, track, artist)


def record_key(rec: Record) -> tuple[Any, ...]:
    """Identity of a stream inside an upload (used for exact de-duplication)."""
    ts, uri, track, artist = rec
    if uri:
        return (ts, uri)
    return (ts, (artist or "").lower(), (track or "").lower())


def parse_uploads(uploads: Sequence[tuple[str, IO[bytes]]]) -> ParseResult:
    """Parse uploaded files (zip archives and/or JSON files) into play records.

    Files are decoded one at a time (only the compact records are kept). If both formats are
    present, the extended history wins (it covers the same streams, with URIs) and the basic
    files are reported in ``ignored_files``.
    """
    results: dict[Kind, ParseResult] = {"extended": ParseResult(), "basic": ParseResult()}
    seen: dict[Kind, set[tuple[Any, ...]]] = {"extended": set(), "basic": set()}
    ignored: list[str] = []
    empty: list[str] = []
    for name, data in _iter_files(uploads):
        if not data:
            ignored.append(name)
            continue
        entries = _load_entries(name, data)
        del data
        file_kind = _detect_kind(name, entries)
        if file_kind is None:  # an empty list
            empty.append(name)
            continue
        acc = results[file_kind]
        acc.files.append(name)
        acc.entries += len(entries)
        for entry in entries:
            rec = _record(file_kind, entry, acc)
            if rec is None:
                continue
            key = record_key(rec)
            if key in seen[file_kind]:
                acc.duplicates += 1
                continue
            seen[file_kind].add(key)
            acc.records.append(rec)

    kind: Kind = "extended" if results["extended"].files else "basic"
    result = results[kind]
    if not result.files and not empty:
        raise ImportFormatError(
            "No streaming history found. Upload the zip from Spotify's “Download your data” "
            "page or the Streaming_History_Audio_*.json / StreamingHistory_music_*.json files."
        )
    result.kind = kind
    result.files += empty
    other: Kind = "basic" if kind == "extended" else "extended"
    result.ignored_files = ignored + results[other].files
    result.records.sort(key=lambda r: r[0])
    return result
