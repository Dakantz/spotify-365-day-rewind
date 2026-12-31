import { describe, expect, it } from 'vitest'
import {
  ALL_TIME_START,
  addDays,
  daysBetween,
  describeRange,
  periodRange,
  rangeToParams,
  timelineScale,
} from '../period'

const now = new Date(2026, 11, 31, 15, 30)

describe('periodRange', () => {
  it('aligns presets to whole days ending tomorrow at midnight', () => {
    const r = periodRange('4w', { now })
    expect(r.to).toEqual(new Date(2027, 0, 1))
    expect(daysBetween(r.from, r.to)).toBe(28)
    expect(daysBetween(periodRange('6m', { now }).from, r.to)).toBe(182)
    expect(daysBetween(periodRange('1y', { now }).from, r.to)).toBe(365)
  })

  it('uses the first play for all time, falling back to a fixed start', () => {
    expect(periodRange('all', { now, firstPlay: new Date(2024, 4, 3, 10) }).from).toEqual(
      new Date(2024, 4, 3),
    )
    expect(periodRange('all', { now }).from).toEqual(ALL_TIME_START)
  })

  it('treats the custom end date as inclusive', () => {
    const r = periodRange('custom', {
      now,
      custom: { from: new Date(2026, 5, 1), to: new Date(2026, 5, 30) },
    })
    expect(r.from).toEqual(new Date(2026, 5, 1))
    expect(r.to).toEqual(new Date(2026, 6, 1))
  })

  it('never returns an inverted custom range', () => {
    const r = periodRange('custom', {
      now,
      custom: { from: new Date(2026, 5, 10), to: new Date(2026, 5, 1) },
    })
    expect(r.to.getTime()).toBeGreaterThan(r.from.getTime())
  })

  it('falls back to 4 weeks for custom without dates', () => {
    expect(periodRange('custom', { now })).toEqual(periodRange('4w', { now }))
  })
})

describe('helpers', () => {
  it('picks a timeline scale by range length', () => {
    const to = new Date(2027, 0, 1)
    expect(timelineScale({ from: addDays(to, -28), to })).toBe('day')
    expect(timelineScale({ from: addDays(to, -182), to })).toBe('week')
    expect(timelineScale({ from: addDays(to, -800), to })).toBe('month')
  })

  it('serialises to ISO params and describes ranges', () => {
    const r = { from: new Date(2026, 11, 4), to: new Date(2027, 0, 1) }
    const p = rangeToParams(r)
    expect(new Date(p.from).getTime()).toBe(r.from.getTime())
    expect(describeRange(r)).toBe('4 Dec – 31 Dec 2026')
  })
})
