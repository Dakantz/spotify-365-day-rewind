/** Builds story slides from the synthetic history, like the backend's /rewind. */
import type { Rewind, Slide } from '@/api/types'
import { me, tracks, toTrackRef } from './catalog'
import { Stats, type Range } from './stats'

export function buildRewind(stats: Stats, r: Range, title: string): Rewind {
  const slides: Slide[] = []
  const summary = stats.summary(r)
  const start = new Date(r.from).toISOString()
  const end = new Date(r.to).toISOString()
  if (summary.plays === 0) {
    return {
      title,
      start,
      end,
      slides: [
        { kind: 'intro', title, user_name: me.name },
        {
          kind: 'outro',
          minutes: 0,
          top_artist: null,
          top_track: null,
          top_genre: null,
          persona: null,
        },
      ],
    }
  }

  slides.push({ kind: 'intro', title, user_name: me.name })
  const len = r.to - r.from
  const prev = stats.totals({ from: r.from - len, to: r.from })
  slides.push({
    kind: 'minutes',
    minutes: summary.minutes,
    plays: summary.plays,
    days_equivalent: Math.round((summary.minutes / 1440) * 10) / 10,
    previous_minutes: prev.plays ? prev.minutes : null,
  })

  const topArtists = stats.topArtists(r)
  const total = topArtists.reduce((s, a) => s + a.minutes, 0)
  const top = topArtists[0]
  if (top) {
    slides.push({
      kind: 'top_artist',
      artist: top.artist,
      plays: top.plays,
      minutes: top.minutes,
      share: total ? top.minutes / total : 0,
    })
    slides.push({ kind: 'top_artists', artists: topArtists.slice(0, 5) })
  }

  const topTracks = stats.topTracks(r)
  const tt = topTracks[0]
  if (tt) {
    let first: string | null = null
    for (const p of stats.plays({ from: 0, to: r.to })) {
      if (tracks[p.ti]?.id === tt.track.id) {
        first = new Date(p.t).toISOString()
        break
      }
    }
    slides.push({
      kind: 'top_track',
      track: tt.track,
      plays: tt.plays,
      minutes: tt.minutes,
      first_played: first,
    })
    slides.push({ kind: 'top_tracks', tracks: topTracks.slice(0, 5) })
  }

  const genres = stats.topGenres(r).slice(0, 5)
  if (genres.length) slides.push({ kind: 'genres', genres })

  const rhythm = stats.rhythm(r, 'UTC')
  if (rhythm.persona && rhythm.peak_hour != null) {
    slides.push({
      kind: 'persona',
      persona: rhythm.persona,
      peak_hour: rhythm.peak_hour,
      by_hour: rhythm.by_hour,
    })
  }

  const days = stats.dayTotals(r)
  const peak = days.sort((a, b) => b.minutes - a.minutes)[0]
  if (peak) {
    const topTi = [...peak.tracks.entries()].sort((a, b) => b[1] - a[1])[0]?.[0]
    slides.push({
      kind: 'peak_day',
      date: peak.date,
      minutes: Math.round(peak.minutes * 10) / 10,
      plays: peak.plays,
      top_track: topTi != null ? toTrackRef(tracks[topTi]!) : null,
    })
  }

  const streaks = stats.streaks(r.to, r)
  if (streaks.longest && streaks.longest.length > 1) {
    slides.push({
      kind: 'streak',
      longest: streaks.longest,
      active_days: summary.active_days,
      total_days: Math.round(len / 86_400_000),
    })
  }

  const disc = stats.discoveries(r, 4)
  if (disc.count > 0) {
    slides.push({
      kind: 'discoveries',
      count: disc.count,
      highlight: disc.artists.map((d) => d.artist),
    })
  }

  const rep = stats.repeats(r, 1)[0]
  if (rep && rep.plays >= 3)
    slides.push({ kind: 'on_repeat', track: rep.track, date: rep.date, plays: rep.plays })

  slides.push({
    kind: 'outro',
    minutes: summary.minutes,
    top_artist: top?.artist ?? null,
    top_track: tt?.track ?? null,
    top_genre: genres[0]?.genre ?? null,
    persona: rhythm.persona,
  })
  return { title, start, end, slides }
}
