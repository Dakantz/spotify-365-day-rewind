/** Fictional catalogue: artists, albums, tracks and public users for the mock API. */
import type { AlbumRef, ArtistRef, Me, PublicUser, TrackRef } from '@/api/types'
import { avatarArt, coverArt } from './artwork'
import { createRng, pick } from '@/utils/random'

const ARTIST_NAMES = [
  'Juniper Vale',
  'Coral Static',
  'Midnight Orchard',
  'Lumen & Lark',
  'Saffron Tide',
  'Oskar Brightwater',
  'Glass Atlas',
  'Nova Reyes',
  'Kite Theory',
  'Ember Lane',
  'Polar Daydream',
  'Hollow Pines',
  'Mira Solano',
  'The Cardinal Hours',
  'Static Bloom',
  'Tessa Moon',
  'Rivers of Felt',
  'Low Satellite',
  'Orchid Arcade',
  'Fable Machine',
  'Dune Choir',
  'Wren Halloway',
  'Copper Lanterns',
  'Isla Fontaine',
  'Neon Harbour',
  'Pocket Galaxy',
  'Velvet Antenna',
  'Marlo Quinn',
  'Sunday Cartographers',
  'Paper Comet',
  'Bramble & Bone',
  'Echo Veranda',
]

const GENRES = [
  'indie pop',
  'dream pop',
  'synthwave',
  'alt r&b',
  'bedroom pop',
  'neo soul',
  'indie folk',
  'post-punk',
  'chillwave',
  'electropop',
  'lo-fi beats',
  'art rock',
  'nu jazz',
  'shoegaze',
  'house',
]

const WORDS_A = [
  'Golden',
  'Paper',
  'Silver',
  'Electric',
  'Quiet',
  'Neon',
  'Slow',
  'Wild',
  'Velvet',
  'Hidden',
  'Lucky',
  'Northern',
  'Glass',
  'Faded',
  'Bright',
  'Lonely',
  'Summer',
  'Satellite',
  'Midnight',
  'Honey',
]
const WORDS_B = [
  'Hours',
  'Lights',
  'Motel',
  'Rivers',
  'Signals',
  'Weather',
  'Gardens',
  'Highway',
  'Postcards',
  'Echoes',
  'Fever',
  'Shoreline',
  'Arcade',
  'Static',
  'Bloom',
  'Parade',
  'Window',
  'Orbit',
  'Daydream',
  'Heartbeat',
]

export interface MockArtist extends ArtistRef {
  /** base popularity weight */
  weight: number
  /** 0..1 position in history where this artist peaks */
  peak: number
  /** width of the popularity bump */
  spread: number
}

export interface MockTrack extends TrackRef {
  artistIndex: number
  weight: number
}

const rng = createRng(365)

function slug(value: string): string {
  return value
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '')
    .slice(0, 12)
}

function id(prefix: string, i: number): string {
  return `${prefix}${String(i).padStart(4, '0')}${slug(ARTIST_NAMES[i % ARTIST_NAMES.length] ?? '')}`.slice(
    0,
    22,
  )
}

export const artists: MockArtist[] = ARTIST_NAMES.map((name, i) => {
  const g1 = pick(rng, GENRES)
  let g2 = pick(rng, GENRES)
  if (g2 === g1) g2 = GENRES[(GENRES.indexOf(g1) + 3) % GENRES.length] ?? g2
  const artistId = id('ar', i)
  return {
    id: artistId,
    uri: `spotify:artist:${artistId}`,
    name,
    image_url: coverArt(`artist-${name}`),
    genres: [g1, g2],
    weight: 1 / Math.pow(i + 1, 0.85),
    // a third of the artists appear only later in the history (discoveries)
    peak: i % 3 === 2 ? 0.75 + rng() * 0.25 : rng(),
    spread: 0.12 + rng() * 0.4,
  }
})

export const albums: (AlbumRef & { artistIndex: number })[] = []
export const tracks: MockTrack[] = []

artists.forEach((artist, ai) => {
  const albumCount = ai < 10 ? 3 : 2
  for (let al = 0; al < albumCount; al++) {
    const albumName = `${pick(rng, WORDS_A)} ${pick(rng, WORDS_B)}`
    const albumId = `al${ai}x${al}${slug(albumName)}`
    const album = {
      id: albumId,
      uri: `spotify:album:${albumId}`,
      name: albumName,
      artist_name: artist.name,
      image_url: coverArt(`album-${albumId}`),
      artistIndex: ai,
    }
    albums.push(album)
    const trackCount = 4 + Math.floor(rng() * 4)
    for (let t = 0; t < trackCount; t++) {
      const trackName =
        rng() < 0.3 ? pick(rng, WORDS_B) : `${pick(rng, WORDS_A)} ${pick(rng, WORDS_B)}`
      const trackId = `tr${ai}x${al}x${t}${slug(trackName)}`
      tracks.push({
        id: trackId,
        uri: `spotify:track:${trackId}`,
        name: trackName,
        artist_id: artist.id,
        artist_name: artist.name,
        album_id: albumId,
        album_name: albumName,
        image_url: album.image_url,
        duration_ms: Math.round(140_000 + rng() * 170_000),
        explicit: rng() < 0.18,
        artistIndex: ai,
        weight: (1 / Math.pow(t + 1, 0.9)) * (al === 0 ? 1.4 : 1),
      })
    }
  }
})

export const tracksByArtist: MockTrack[][] = artists.map((_, ai) =>
  tracks.filter((t) => t.artistIndex === ai),
)

export function toTrackRef(t: MockTrack): TrackRef {
  const { artistIndex: _a, weight: _w, ...ref } = t
  return ref
}

export function toArtistRef(a: MockArtist): ArtistRef {
  const { weight: _w, peak: _p, spread: _s, ...ref } = a
  return ref
}

export function toAlbumRef(a: AlbumRef & { artistIndex: number }): AlbumRef {
  const { artistIndex: _a, ...ref } = a
  return ref
}

const USER_NAMES = [
  'Noor Haddad',
  'Felix Brandt',
  'Ayla Moreno',
  'Kenji Watanabe',
  'Priya Raman',
  'Leo Fitzgerald',
  'Zoe Achterberg',
  'Malik Osei',
  'Ines Carvalho',
  'Tomás Novak',
  'Hana Lindqvist',
  'Ravi Mehta',
]

export const users: (PublicUser & { taste: number })[] = USER_NAMES.map((name, i) => ({
  id: `user_${slug(name)}`,
  name,
  image_url: avatarArt(`user-${name}`, name),
  taste: i,
}))

export const me: Me = {
  id: 'user_jamielark',
  name: 'Jamie Lark',
  email: 'jamie@example.com',
  image_url: avatarArt('me', 'Jamie Lark'),
  report_weekly: true,
  report_monthly: false,
  allow_public_display: true,
  first_play: null,
  total_plays: 0,
}

export const mePublic: PublicUser = { id: me.id, name: me.name, image_url: me.image_url }
