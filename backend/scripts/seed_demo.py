"""Seed a database with fictional demo listening data (for local development and UX testing).

    uv run python -m scripts.seed_demo            # uses DATABASE_URL / REDIS_URL
    uv run python -m scripts.seed_demo --print-token

Creates three users (two public) with ~2 years of plays and warms the artwork cache with
generated SVG covers so the UI looks complete without contacting Spotify.
"""

import argparse
import asyncio
import base64
import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.db import session_scope
from app.core.redis import get_redis
from app.core.security import create_token
from app.models import Album, Artist, ArtistGenre, Genre, Play, Song, User
from app.spotify.catalog import Catalog

GENRES = [
    "indie pop",
    "electropop",
    "nu jazz",
    "lo-fi beats",
    "post-punk",
    "dream pop",
    "synthwave",
    "neo soul",
    "art rock",
    "ambient",
]
WORDS = [
    "Coral",
    "Static",
    "Juniper",
    "Vale",
    "Lumen",
    "Lark",
    "Saffron",
    "Tide",
    "Neon",
    "Harbor",
    "Velvet",
    "Echo",
    "Paper",
    "Moon",
    "Glass",
    "River",
    "Golden",
    "Hour",
    "Quiet",
    "Weather",
    "Satellite",
    "Bloom",
    "Northern",
    "Window",
    "Honey",
    "Lights",
]
PALETTE = ["#1ed760", "#ff5a36", "#ffd23f", "#c89bff", "#3ec9d6", "#ff8fc7", "#f2994a"]


def cover(seed: int) -> str:
    rnd = random.Random(seed)
    a, b, c = rnd.sample(PALETTE, 3)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{a}"/>'
        f'<stop offset="1" stop-color="{b}"/></linearGradient></defs>'
        f'<rect width="100" height="100" fill="url(#g)"/>'
        f'<circle cx="{rnd.randint(30, 70)}" cy="{rnd.randint(30, 70)}" r="{rnd.randint(14, 30)}" fill="{c}"/>'
        f'<path d="M0 {rnd.randint(60, 80)} Q50 {rnd.randint(40, 90)} 100 {rnd.randint(60, 80)} V100 H0Z" '
        f'fill="#0b130f" opacity=".35"/></svg>'
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


async def seed(days: int, print_token: bool) -> None:
    rnd = random.Random(365)
    redis = await get_redis()
    catalog = Catalog(redis)
    async with session_scope() as s:
        if (await s.execute(select(User).limit(1))).first():
            print("Database already has users - not seeding.")
            return
        genres = []
        for name in GENRES:
            g = Genre(name=name)
            s.add(g)
            genres.append(g)
        await s.flush()
        songs: list[Song] = []
        for i in range(30):
            name = f"{rnd.choice(WORDS)} {rnd.choice(WORDS)}"
            artist = Artist(name=name, uri=f"spotify:artist:demoartist{i:03d}")
            s.add(artist)
            await s.flush()
            await catalog.remember(artist.uri, {"image_url": cover(i), "genres": []})
            for g in rnd.sample(genres, rnd.randint(1, 3)):
                s.add(ArtistGenre(artistid=artist.artistid, gid=g.gid))
            for j in range(rnd.randint(1, 3)):
                album = Album(
                    name=f"{rnd.choice(WORDS)} {rnd.choice(WORDS)}",
                    uri=f"spotify:album:demoalbum{i:03d}{j}",
                    artistid=artist.artistid,
                )
                s.add(album)
                await s.flush()
                await catalog.remember(album.uri, {"image_url": cover(1000 + i * 10 + j)})
                for k in range(rnd.randint(4, 10)):
                    song = Song(
                        name=f"{rnd.choice(WORDS)} {rnd.choice(WORDS)}",
                        uri=f"spotify:track:demotrack{i:03d}{j}{k}",
                        duration_ms=rnd.randint(120_000, 330_000),
                        explicit=rnd.random() < 0.15,
                        albumid=album.albumid,
                        artistid=artist.artistid,
                    )
                    s.add(song)
                    songs.append(song)
        await s.flush()

        users = []
        for name, public in [("Jamie", True), ("Robin", True), ("Sam", False)]:
            u = User(
                name=name,
                email=f"{name.lower()}@example.com",
                token="demo",
                refreshtoken="demo",
                redirecturl="http://localhost:5173/callback",
                uri=f"spotify:user:demo{name.lower()}",
                allow_public_display=public,
            )
            s.add(u)
            users.append(u)
        await s.flush()

        now = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
        rows = []
        for u in users:
            favourites = rnd.sample(songs, 40)
            weights = [rnd.paretovariate(1.2) for _ in favourites]
            night = rnd.random() < 0.5
            for d in range(days):
                day = now - timedelta(days=d)
                if rnd.random() < 0.12:
                    continue
                for _ in range(rnd.randint(5, 45)):
                    hour = int(rnd.gauss(23 if night else 17, 3)) % 24
                    t = day.replace(hour=hour, minute=rnd.randint(0, 59), second=rnd.randint(0, 59))
                    if t > now:
                        continue
                    pool = favourites if rnd.random() < 0.7 else songs
                    song = rnd.choices(pool, weights if pool is favourites else None)[0]
                    rows.append({"time": t, "songid": song.songid, "userid": u.userid})
        for i in range(0, len(rows), 5000):
            await s.execute(pg_insert(Play).on_conflict_do_nothing(), rows[i : i + 5000])
        print(f"Seeded {len(users)} users, {len(songs)} songs, {len(rows)} plays.")
        if print_token:
            print("JWT for Jamie:", create_token(users[0].userid))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--days", type=int, default=730)
    p.add_argument("--print-token", action="store_true")
    a = p.parse_args()
    asyncio.run(seed(a.days, a.print_token))


if __name__ == "__main__":
    main()
