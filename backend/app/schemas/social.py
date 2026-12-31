from app.schemas.common import ArtistRef, Model, PublicUser, RankedArtist, RankedTrack, RecentPlay


class LeaderboardEntry(Model):
    rank: int
    user: PublicUser
    plays: int
    minutes: float
    is_me: bool


class PublicProfile(Model):
    user: PublicUser
    top_artists: list[RankedArtist]
    top_tracks: list[RankedTrack]
    recent: list[RecentPlay]
    minutes_30d: float


class SharedArtist(Model):
    artist: ArtistRef
    my_minutes: float
    their_minutes: float


class Comparison(Model):
    me: PublicUser
    other: PublicUser
    match: int  # 0..100 taste match
    shared_artists: list[SharedArtist]
    shared_tracks: list[RankedTrack]  # tracks in both top lists; minutes = combined
    only_me: list[ArtistRef]
    only_them: list[ArtistRef]
