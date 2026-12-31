/** Hand-picked fixtures covering every slide kind (used by tests and the mock API docs). */
import type { Rewind, Slide } from '@/api/types'
import { artists, me, toArtistRef, toTrackRef, tracks } from './catalog'

const a = (i: number) => toArtistRef(artists[i]!)
const t = (i: number) => toTrackRef(tracks[i]!)
const byHour = Array.from({ length: 24 }, (_, h) => (h >= 18 && h <= 23 ? 120 + h : 20 + h))

export const ALL_SLIDES: Slide[] = [
  { kind: 'intro', title: 'Your 2026 on repeat', user_name: me.name },
  { kind: 'minutes', minutes: 41234, plays: 12034, days_equivalent: 28.6, previous_minutes: 35000 },
  { kind: 'top_artist', artist: a(0), plays: 812, minutes: 2950, share: 0.071 },
  {
    kind: 'top_artists',
    artists: [0, 1, 2, 3, 4].map((i) => ({
      rank: i + 1,
      artist: a(i),
      plays: 800 - i * 90,
      minutes: 2900 - i * 300,
    })),
  },
  { kind: 'top_track', track: t(0), plays: 141, minutes: 470, first_played: '2025-03-14T19:02:00' },
  {
    kind: 'top_tracks',
    tracks: [0, 5, 9, 12, 20].map((i, r) => ({
      rank: r + 1,
      track: t(i),
      plays: 140 - r * 12,
      minutes: 460 - r * 40,
    })),
  },
  {
    kind: 'genres',
    genres: ['indie pop', 'synthwave', 'neo soul', 'dream pop'].map((g, i) => ({
      rank: i + 1,
      genre: g,
      plays: 900 - i * 100,
      minutes: 3000 - i * 400,
      share: 0.34 - i * 0.06,
    })),
  },
  { kind: 'persona', persona: 'night_owl', peak_hour: 22, by_hour: byHour },
  { kind: 'peak_day', date: '2026-03-14', minutes: 612, plays: 171, top_track: t(3) },
  {
    kind: 'streak',
    longest: { start: '2026-02-01', end: '2026-04-12', length: 71 },
    active_days: 331,
    total_days: 365,
  },
  { kind: 'discoveries', count: 42, highlight: [a(5), a(8), a(11)] },
  { kind: 'on_repeat', track: t(7), date: '2026-06-02', plays: 23 },
  {
    kind: 'outro',
    minutes: 41234,
    top_artist: a(0),
    top_track: t(0),
    top_genre: 'indie pop',
    persona: 'night_owl',
  },
]

export const FULL_REWIND: Rewind = {
  title: 'Your 2026 on repeat',
  start: '2026-01-01T00:00:00',
  end: '2027-01-01T00:00:00',
  slides: ALL_SLIDES,
}
