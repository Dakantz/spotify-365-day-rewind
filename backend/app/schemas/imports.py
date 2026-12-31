"""Full-history import (Spotify privacy data export) status."""

from datetime import datetime
from typing import Literal

from pydantic import computed_field

from app.schemas.common import Model

ImportState = Literal["queued", "resolving", "importing", "done", "failed"]


class ImportStatus(Model):
    id: str
    state: ImportState
    kind: Literal["extended", "basic"] | None = None  # export format that was imported
    error: str | None = None
    created_at: datetime
    updated_at: datetime
    finished_at: datetime | None = None

    # what the upload contained (known right after the upload)
    files: list[str] = []  # history files that are imported
    ignored_files: list[str] = []  # video/podcast files, basic files next to extended ones
    entries: int = 0  # streams in those files
    plays: int = 0  # streams that count as music plays (>= 30 s), after in-upload dedupe
    skipped_short: int = 0  # streams shorter than 30 s
    skipped_non_music: int = 0  # podcasts, audiobooks, unidentifiable entries
    skipped_invalid: int = 0  # entries without a valid timestamp
    duplicates: int = 0  # identical streams within the upload
    first_play: datetime | None = None  # naive UTC
    last_play: datetime | None = None

    # progress (filled by the worker)
    tracks_total: int = 0  # unique tracks that need resolving
    tracks_resolved: int = 0
    tracks_unresolved: int = 0
    lookups_done: int = 0  # tracks looked at so far (resolved + unresolved)
    plays_processed: int = 0
    plays_imported: int = 0  # new rows in plays
    plays_existing: int = 0  # already present (synced or imported before, ±90 s)
    plays_unresolved: int = 0  # plays whose track could not be identified

    @computed_field  # type: ignore[prop-decorator]
    @property
    def progress(self) -> float:
        """0..1 – resolving counts for the first half, inserting for the second."""
        if self.state == "done":
            return 1.0
        if self.state == "queued" or self.state == "failed" and not self.plays_processed:
            return 0.0
        resolve = self.lookups_done / self.tracks_total if self.tracks_total else 1.0
        insert = self.plays_processed / self.plays if self.plays else 1.0
        if self.state == "resolving":
            insert = 0.0
        return round(min(1.0, 0.5 * resolve + 0.5 * insert), 3)
