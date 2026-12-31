/**
 * Synthetic listening history (~2 years) generated deterministically from the catalogue.
 * Plays are stored compactly as parallel typed arrays sorted by time.
 */
import { artists, tracks, tracksByArtist } from './catalog'
import { createRng, weightedIndex } from '@/utils/random'

export interface History {
  times: Float64Array
  trackIdx: Uint16Array
  length: number
}

const HISTORY_DAYS = 760

// Hour-of-day profile: evening-heavy with a small morning commute bump.
const HOUR_WEIGHTS = [
  1.4, 0.8, 0.4, 0.2, 0.1, 0.2, 0.8, 2.2, 3.2, 2.6, 2.2, 2.4, 2.8, 2.6, 2.4, 2.6, 3, 3.6, 4.4, 5,
  5.2, 4.8, 3.6, 2.4,
]
const WEEKDAY_FACTOR = [0.9, 0.95, 1, 1, 1.15, 1.35, 1.2] // Monday-first

export function generateHistory(now: Date = new Date()): History {
  const rng = createRng(20260101)
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const times: number[] = []
  const idx: number[] = []
  const hourTotal = HOUR_WEIGHTS.reduce((a, b) => a + b, 0)

  for (let d = HISTORY_DAYS; d >= 0; d--) {
    const day = new Date(today)
    day.setDate(today.getDate() - d)
    const progress = 1 - d / HISTORY_DAYS // 0 = oldest, 1 = today
    // first weeks ramp up; then occasional days off
    if (rng() < (d > HISTORY_DAYS - 20 ? 0.5 : 0.07)) continue
    const weekday = (day.getDay() + 6) % 7
    const season = 1 + 0.35 * Math.sin(progress * Math.PI * 4.2)
    const base = 26 + 22 * progress
    const count = Math.max(
      1,
      Math.round(base * season * (WEEKDAY_FACTOR[weekday] ?? 1) * (0.55 + rng() * 0.9)),
    )

    // artist weights drift over time to create eras and discoveries
    const weights = artists.map((a) => {
      const dist = (progress - a.peak) / a.spread
      const notYet = progress < a.peak - a.spread * 1.2 && a.peak > 0.74 ? 0 : 1
      return a.weight * (0.15 + Math.exp(-dist * dist)) * notYet
    })
    const wTotal = weights.reduce((a, b) => a + b, 0)

    // an "on repeat" day: one track hammered many times
    const repeatTrack = rng() < 0.05 ? Math.floor(rng() * tracks.length) : -1

    for (let p = 0; p < count; p++) {
      const hour = weightedIndex(rng, HOUR_WEIGHTS, hourTotal)
      const t = new Date(day)
      t.setHours(hour, Math.floor(rng() * 60), Math.floor(rng() * 60), 0)
      if (t.getTime() > now.getTime()) continue
      let trackIndex: number
      if (repeatTrack >= 0 && rng() < 0.45) {
        trackIndex = repeatTrack
      } else {
        const ai = weightedIndex(rng, weights, wTotal)
        const pool = tracksByArtist[ai] ?? []
        const ti = weightedIndex(
          rng,
          pool.map((tr) => tr.weight),
        )
        trackIndex = tracks.indexOf(pool[ti] ?? tracks[0]!)
      }
      times.push(t.getTime())
      idx.push(trackIndex)
    }
  }

  // ensure a play in the last few minutes so "first plays" and recent feel live
  times.push(now.getTime() - 3 * 60_000)
  idx.push(0)

  const order = times.map((_, i) => i).sort((a, b) => (times[a] ?? 0) - (times[b] ?? 0))
  const history: History = {
    times: new Float64Array(order.length),
    trackIdx: new Uint16Array(order.length),
    length: order.length,
  }
  order.forEach((o, i) => {
    history.times[i] = times[o] ?? 0
    history.trackIdx[i] = idx[o] ?? 0
  })
  return history
}

/** Index of the first play with time >= t. */
export function lowerBound(h: History, t: number): number {
  let lo = 0
  let hi = h.length
  while (lo < hi) {
    const mid = (lo + hi) >> 1
    if ((h.times[mid] ?? 0) < t) lo = mid + 1
    else hi = mid
  }
  return lo
}
