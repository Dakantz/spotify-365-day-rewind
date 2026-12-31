"""A small deterministic listening history shared by the stats/social/rewind tests.

Window under test: ``[2026-03-01, 2026-03-08)`` UTC (2026-03-01 is a Sunday).

Songs (minutes): s1 Aurora 3 (clean), s2 Aurora 4 (explicit), s3 Bonobo 5, s4 Caribou 2,
s5 Daft 6. Genres: Aurora = pop+indie, Bonobo = electronic, Caribou = electronic+indie, Daft none.

alice (public)  in window: s1 x3, s2 x1, s3 x2, s4 x1 -> 7 plays / 25 min
                before:    s3 2026-02-25 12:00 (previous period), s4 2025-06-01 12:00
bob (public)    in window: s3 03-02 12:00, s5 03-03 12:00, s5 03-04 12:00 -> 3 plays / 17 min
carol (private) in window: s3 x3 on 03-04 -> 3 plays / 15 min
"""

from dataclasses import dataclass
from datetime import datetime

from app.models import Artist, Song, User
from app.services.stats import Window
from tests.factories import Factory

START = datetime(2026, 3, 1)
END = datetime(2026, 3, 8)


def dt(day: str, hm: str = "12:00") -> datetime:
    return datetime.fromisoformat(f"{day}T{hm}")


@dataclass
class World:
    alice: User
    bob: User
    carol: User
    aurora: Artist
    bonobo: Artist
    caribou: Artist
    daft: Artist
    s1: Song
    s2: Song
    s3: Song
    s4: Song
    s5: Song

    def window(self, user: User | None, tz: str = "UTC") -> Window:
        return Window(START, END, user.userid if user else None, tz)


async def seed_world(f: Factory) -> World:
    alice = await f.user("Alice", public=True)
    bob = await f.user("Bob", public=True)
    carol = await f.user("Carol", public=False)
    aurora = await f.artist("Aurora", ["pop", "indie"])
    bonobo = await f.artist("Bonobo", ["electronic"])
    caribou = await f.artist("Caribou", ["electronic", "indie"])
    daft = await f.artist("Daft")
    s1 = await f.song("Runaway", aurora, duration_ms=180_000)
    s2 = await f.song("Queendom", aurora, duration_ms=240_000, explicit=True)
    s3 = await f.song("Kerala", bonobo, duration_ms=300_000)
    s4 = await f.song("Odessa", caribou, duration_ms=120_000)
    s5 = await f.song("Veridis", daft, duration_ms=360_000)

    await f.plays(alice, s1, [dt("2026-03-01", "08:00"), dt("2026-03-01", "08:10")])
    await f.plays(alice, s1, [dt("2026-03-02", "09:00")])
    await f.plays(alice, s2, [dt("2026-03-02", "20:00")])
    await f.plays(alice, s3, [dt("2026-03-03", "23:30"), dt("2026-03-05", "23:00")])
    await f.plays(alice, s4, [dt("2026-03-05", "10:00")])
    await f.plays(alice, s3, [dt("2026-02-25", "12:00")])
    await f.plays(alice, s4, [dt("2025-06-01", "12:00")])

    await f.plays(bob, s3, [dt("2026-03-02")])
    await f.plays(bob, s5, [dt("2026-03-03"), dt("2026-03-04")])

    await f.plays(carol, s3, [dt("2026-03-04", "10:00"), dt("2026-03-04", "11:00")])
    await f.plays(carol, s3, [dt("2026-03-04", "13:00")])
    return World(alice, bob, carol, aurora, bonobo, caribou, daft, s1, s2, s3, s4, s5)
