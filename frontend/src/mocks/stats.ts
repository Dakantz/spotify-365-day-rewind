/** Aggregations over the synthetic history, mirroring the backend endpoints. */
import type {
  ArtistDetail,
  Calendar,
  DateRange,
  Discoveries,
  Persona,
  RankedAlbum,
  RankedArtist,
  RankedGenre,
  RankedTrack,
  RepeatDay,
  Rhythm,
  Scale,
  Streaks,
  Summary,
  Timeline,
  TimelinePoint,
} from '@/api/types'
import { albums, artists, toAlbumRef, toArtistRef, toTrackRef, tracks } from './catalog'
import { lowerBound, type History } from './history'

export interface Range {
  from: number
  to: number
}

const DAY = 86_400_000

function dayKey(t: number): string {
  const d = new Date(t)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

function startOfDay(t: number): number {
  const d = new Date(t)
  return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()
}

/** Naive local wall-clock ISO string (no zone), like the backend's TimelinePoint.start. */
export function naiveLocal(t: number): string {
  const d = new Date(t)
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:00`
}

const minutesOf = (ti: number) => (tracks[ti]?.duration_ms ?? 0) / 60_000
const round1 = (v: number) => Math.round(v * 10) / 10

export class Stats {
  readonly firstSeenArtist: Map<number, number> = new Map()

  constructor(readonly h: History) {
    for (let i = 0; i < h.length; i++) {
      const ai = tracks[h.trackIdx[i] ?? 0]?.artistIndex ?? 0
      if (!this.firstSeenArtist.has(ai)) this.firstSeenArtist.set(ai, h.times[i] ?? 0)
    }
  }

  get firstPlay(): number {
    return this.h.times[0] ?? Date.now()
  }

  /** Iterate plays in [from, to). */
  *plays(r: Range): Generator<{ t: number; ti: number }> {
    const end = Math.min(lowerBound(this.h, r.to), this.h.length)
    for (let i = lowerBound(this.h, r.from); i < end; i++) {
      yield { t: this.h.times[i] ?? 0, ti: this.h.trackIdx[i] ?? 0 }
    }
  }

  totals(r: Range): { plays: number; minutes: number } {
    let plays = 0
    let minutes = 0
    for (const p of this.plays(r)) {
      plays++
      minutes += minutesOf(p.ti)
    }
    return { plays, minutes: round1(minutes) }
  }

  summary(r: Range, scale = 1): Summary {
    const tracksSeen = new Set<number>()
    const artistsSeen = new Set<number>()
    const albumsSeen = new Set<string>()
    const days = new Set<string>()
    let plays = 0
    let minutes = 0
    let explicit = 0
    for (const p of this.plays(r)) {
      const track = tracks[p.ti]
      if (!track) continue
      plays++
      minutes += minutesOf(p.ti)
      if (track.explicit) explicit++
      tracksSeen.add(p.ti)
      artistsSeen.add(track.artistIndex)
      albumsSeen.add(track.album_id)
      days.add(dayKey(p.t))
    }
    let newArtists = 0
    for (const [, first] of this.firstSeenArtist) if (first >= r.from && first < r.to) newArtists++
    const len = r.to - r.from
    const prev = this.totals({ from: r.from - len, to: r.from })
    return {
      start: new Date(r.from).toISOString(),
      end: new Date(r.to).toISOString(),
      plays: plays * scale,
      minutes: round1(minutes * scale),
      unique_tracks: tracksSeen.size,
      unique_artists: artistsSeen.size,
      unique_albums: albumsSeen.size,
      active_days: days.size,
      avg_minutes_per_active_day: days.size ? round1((minutes * scale) / days.size) : 0,
      new_artists: scale === 1 ? newArtists : 0,
      explicit_share: plays ? explicit / plays : 0,
      avg_track_minutes: plays ? round1(minutes / plays) : 0,
      previous:
        prev.plays > 0
          ? { plays: prev.plays * scale, minutes: round1(prev.minutes * scale) }
          : null,
    }
  }

  timeline(r: Range, scale: Scale, factor = 1): Timeline {
    const bucketStart = (t: number): number => {
      const d = new Date(t)
      if (scale === 'hour')
        return new Date(d.getFullYear(), d.getMonth(), d.getDate(), d.getHours()).getTime()
      if (scale === 'day') return startOfDay(t)
      if (scale === 'week') {
        const s = new Date(startOfDay(t))
        s.setDate(s.getDate() - ((s.getDay() + 6) % 7))
        return s.getTime()
      }
      return new Date(d.getFullYear(), d.getMonth(), 1).getTime()
    }
    const next = (t: number): number => {
      const d = new Date(t)
      if (scale === 'hour') return t + 3_600_000
      if (scale === 'day') return new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1).getTime()
      if (scale === 'week')
        return new Date(d.getFullYear(), d.getMonth(), d.getDate() + 7).getTime()
      return new Date(d.getFullYear(), d.getMonth() + 1, 1).getTime()
    }
    const buckets = new Map<number, TimelinePoint>()
    for (let b = bucketStart(r.from); b < r.to; b = next(b)) {
      buckets.set(b, { start: naiveLocal(b), plays: 0, minutes: 0 })
    }
    for (const p of this.plays(r)) {
      const pt = buckets.get(bucketStart(p.t))
      if (!pt) continue
      pt.plays += factor
      pt.minutes += minutesOf(p.ti) * factor
    }
    const points = [...buckets.values()].map((p) => ({ ...p, minutes: round1(p.minutes) }))
    return { scale, points }
  }

  topTracks(r: Range, factor = 1): RankedTrack[] {
    const agg = new Map<number, { plays: number; minutes: number }>()
    for (const p of this.plays(r)) {
      const a = agg.get(p.ti) ?? { plays: 0, minutes: 0 }
      a.plays += factor
      a.minutes += minutesOf(p.ti) * factor
      agg.set(p.ti, a)
    }
    return [...agg.entries()]
      .sort((a, b) => b[1].plays - a[1].plays || b[1].minutes - a[1].minutes)
      .map(([ti, a], i) => ({
        rank: i + 1,
        track: toTrackRef(tracks[ti]!),
        plays: a.plays,
        minutes: round1(a.minutes),
      }))
  }

  private artistAgg(r: Range, factor = 1): Map<number, { plays: number; minutes: number }> {
    const agg = new Map<number, { plays: number; minutes: number }>()
    for (const p of this.plays(r)) {
      const ai = tracks[p.ti]?.artistIndex ?? 0
      const a = agg.get(ai) ?? { plays: 0, minutes: 0 }
      a.plays += factor
      a.minutes += minutesOf(p.ti) * factor
      agg.set(ai, a)
    }
    return agg
  }

  topArtists(r: Range, factor = 1): RankedArtist[] {
    return [...this.artistAgg(r, factor).entries()]
      .sort((a, b) => b[1].minutes - a[1].minutes)
      .map(([ai, a], i) => ({
        rank: i + 1,
        artist: toArtistRef(artists[ai]!),
        plays: a.plays,
        minutes: round1(a.minutes),
      }))
  }

  topAlbums(r: Range, factor = 1): RankedAlbum[] {
    const agg = new Map<string, { plays: number; minutes: number }>()
    for (const p of this.plays(r)) {
      const id = tracks[p.ti]?.album_id ?? ''
      const a = agg.get(id) ?? { plays: 0, minutes: 0 }
      a.plays += factor
      a.minutes += minutesOf(p.ti) * factor
      agg.set(id, a)
    }
    return [...agg.entries()]
      .sort((a, b) => b[1].minutes - a[1].minutes)
      .map(([id, a], i) => ({
        rank: i + 1,
        album: toAlbumRef(albums.find((al) => al.id === id)!),
        plays: a.plays,
        minutes: round1(a.minutes),
      }))
  }

  topGenres(r: Range, factor = 1): RankedGenre[] {
    const agg = new Map<string, { plays: number; minutes: number }>()
    let total = 0
    for (const p of this.plays(r)) {
      const track = tracks[p.ti]
      if (!track) continue
      const m = minutesOf(p.ti) * factor
      total += m
      for (const g of artists[track.artistIndex]?.genres ?? []) {
        const a = agg.get(g) ?? { plays: 0, minutes: 0 }
        a.plays += factor
        a.minutes += m
        agg.set(g, a)
      }
    }
    return [...agg.entries()]
      .sort((a, b) => b[1].minutes - a[1].minutes)
      .map(([genre, a], i) => ({
        rank: i + 1,
        genre,
        plays: a.plays,
        minutes: round1(a.minutes),
        share: total ? a.minutes / total : 0,
      }))
  }

  rhythm(r: Range, tz: string, factor = 1): Rhythm {
    const heatmap = Array.from({ length: 7 }, () => Array<number>(24).fill(0))
    for (const p of this.plays(r)) {
      const d = new Date(p.t)
      const row = heatmap[(d.getDay() + 6) % 7]!
      row[d.getHours()] = (row[d.getHours()] ?? 0) + minutesOf(p.ti) * factor
    }
    const by_hour = Array.from({ length: 24 }, (_, h) =>
      round1(heatmap.reduce((s, row) => s + (row[h] ?? 0), 0)),
    )
    const by_weekday = heatmap.map((row) => round1(row.reduce((a, b) => a + b, 0)))
    const total = by_hour.reduce((a, b) => a + b, 0)
    const argmax = (xs: number[]) => xs.reduce((best, v, i) => (v > (xs[best] ?? 0) ? i : best), 0)
    return {
      heatmap: heatmap.map((row) => row.map(round1)),
      by_hour,
      by_weekday,
      peak_hour: total ? argmax(by_hour) : null,
      peak_weekday: total ? argmax(by_weekday) : null,
      persona: total ? personaFor(by_hour) : null,
      tz,
    }
  }

  calendar(year: number): Calendar {
    const r = { from: new Date(year, 0, 1).getTime(), to: new Date(year + 1, 0, 1).getTime() }
    const days = new Map<string, { plays: number; minutes: number }>()
    for (const p of this.plays(r)) {
      const k = dayKey(p.t)
      const a = days.get(k) ?? { plays: 0, minutes: 0 }
      a.plays++
      a.minutes += minutesOf(p.ti)
      days.set(k, a)
    }
    const list = [...days.entries()].map(([date, a]) => ({
      date,
      plays: a.plays,
      minutes: round1(a.minutes),
    }))
    return {
      year,
      days: list,
      max_minutes: list.reduce((m, d) => Math.max(m, d.minutes), 0),
      total_minutes: round1(list.reduce((s, d) => s + d.minutes, 0)),
    }
  }

  activeDays(r: Range = { from: 0, to: Infinity }): Set<string> {
    const set = new Set<string>()
    for (const p of this.plays(r)) set.add(dayKey(p.t))
    return set
  }

  streaks(now = Date.now(), r: Range = { from: 0, to: Infinity }): Streaks {
    const days = [...this.activeDays(r)].sort()
    let longest: DateRange | null = null
    let runStart = 0
    const toTime = (k: string) => new Date(`${k}T00:00:00`).getTime()
    for (let i = 1; i <= days.length; i++) {
      const contiguous =
        i < days.length && Math.round((toTime(days[i]!) - toTime(days[i - 1]!)) / DAY) === 1
      if (!contiguous) {
        const length = i - runStart
        if (!longest || length > longest.length) {
          longest = { start: days[runStart]!, end: days[i - 1]!, length }
        }
        runStart = i
      }
    }
    let current: DateRange | null = null
    const last = days[days.length - 1]
    if (last) {
      const gap = Math.round((startOfDay(now) - toTime(last)) / DAY)
      if (gap <= 1) {
        let s = days.length - 1
        while (s > 0 && Math.round((toTime(days[s]!) - toTime(days[s - 1]!)) / DAY) === 1) s--
        current = { start: days[s]!, end: last, length: days.length - s }
      }
    }
    return { current, longest }
  }

  discoveries(r: Range, limit: number): Discoveries {
    const found: { ai: number; first: number }[] = []
    for (const [ai, first] of this.firstSeenArtist) {
      if (first >= r.from && first < r.to) found.push({ ai, first })
    }
    const agg = this.artistAgg(r)
    found.sort((a, b) => (agg.get(b.ai)?.plays ?? 0) - (agg.get(a.ai)?.plays ?? 0))
    return {
      count: found.length,
      artists: found.slice(0, limit).map((f) => ({
        artist: toArtistRef(artists[f.ai]!),
        first_played: new Date(f.first).toISOString(),
        plays: agg.get(f.ai)?.plays ?? 0,
      })),
    }
  }

  repeats(r: Range, limit: number): RepeatDay[] {
    const agg = new Map<string, number>()
    for (const p of this.plays(r)) {
      const k = `${dayKey(p.t)}|${p.ti}`
      agg.set(k, (agg.get(k) ?? 0) + 1)
    }
    return [...agg.entries()]
      .sort((a, b) => b[1] - a[1])
      .slice(0, limit)
      .map(([k, plays]) => {
        const [date, ti] = k.split('|')
        return { track: toTrackRef(tracks[Number(ti)]!), date: date!, plays }
      })
  }

  dayTotals(
    r: Range,
  ): { date: string; plays: number; minutes: number; tracks: Map<number, number> }[] {
    const map = new Map<
      string,
      { date: string; plays: number; minutes: number; tracks: Map<number, number> }
    >()
    for (const p of this.plays(r)) {
      const k = dayKey(p.t)
      const d = map.get(k) ?? { date: k, plays: 0, minutes: 0, tracks: new Map() }
      d.plays++
      d.minutes += minutesOf(p.ti)
      d.tracks.set(p.ti, (d.tracks.get(p.ti) ?? 0) + 1)
      map.set(k, d)
    }
    return [...map.values()]
  }

  artistDetail(artistId: string, r: Range): ArtistDetail | null {
    const ai = artists.findIndex((a) => a.id === artistId)
    if (ai < 0) return null
    const ranking = this.topArtists(r)
    const entry = ranking.find((x) => x.artist.id === artistId)
    const total = ranking.reduce((s, x) => s + x.minutes, 0)
    let first: number | null = null
    let last: number | null = null
    for (let i = 0; i < this.h.length; i++) {
      if (tracks[this.h.trackIdx[i] ?? 0]?.artistIndex === ai) {
        first ??= this.h.times[i] ?? null
        last = this.h.times[i] ?? null
      }
    }
    // monthly timeline over at least the last 12 months
    const tlFrom = Math.min(
      r.from,
      new Date(new Date(r.to).getFullYear() - 1, new Date(r.to).getMonth() + 1, 1).getTime(),
    )
    const tl = this.timeline({ from: tlFrom, to: r.to }, 'month')
    const perMonth = new Map(tl.points.map((p) => [p.start, { ...p, plays: 0, minutes: 0 }]))
    for (const p of this.plays({ from: tlFrom, to: r.to })) {
      if (tracks[p.ti]?.artistIndex !== ai) continue
      const d = new Date(p.t)
      const key = naiveLocal(new Date(d.getFullYear(), d.getMonth(), 1).getTime())
      const pt = perMonth.get(key)
      if (pt) {
        pt.plays++
        pt.minutes = round1(pt.minutes + minutesOf(p.ti))
      }
    }
    const topTracks = this.topTracks(r)
      .filter((t) => t.track.artist_id === artistId)
      .map((t, i) => ({ ...t, rank: i + 1 }))
    const listeners = 4 + (ai % 9)
    return {
      artist: toArtistRef(artists[ai]!),
      plays: entry?.plays ?? 0,
      minutes: entry?.minutes ?? 0,
      first_played: first ? new Date(first).toISOString() : null,
      last_played: last ? new Date(last).toISOString() : null,
      rank: entry?.rank ?? null,
      share: entry && total ? entry.minutes / total : 0,
      timeline: [...perMonth.values()],
      top_tracks: topTracks.slice(0, 10),
      listener_rank: entry ? 1 + (ai % 4) : null,
      listeners,
    }
  }
}

export function personaFor(byHour: number[]): Persona {
  const sum = (from: number, to: number) => {
    let s = 0
    for (let h = from; h < to; h++) s += byHour[h % 24] ?? 0
    return s
  }
  const buckets: [Persona, number][] = [
    ['early_bird', sum(5, 11) / 6],
    ['daytime', sum(11, 17) / 6],
    ['evening', sum(17, 22) / 5],
    ['night_owl', sum(22, 29) / 7],
  ]
  return buckets.sort((a, b) => b[1] - a[1])[0]![0]
}
