import { describe, expect, it } from 'vitest'
import {
  firstName,
  formatCompact,
  formatDelta,
  formatDuration,
  formatHour,
  formatNumber,
  formatPlays,
  formatShortDate,
  formatMonth,
  plural,
  capitalize,
  formatPercent,
  formatRelative,
  formatTrackLength,
  parseIsoDate,
  relativeChange,
  toIsoDate,
} from '../format'

describe('format', () => {
  it('formats integers with grouping and guards bad input', () => {
    expect(formatNumber(12345.6)).toBe('12,346')
    expect(formatNumber(null)).toBe('0')
    expect(formatNumber(Number.NaN)).toBe('0')
  })

  it('formats compact numbers only above 10k', () => {
    expect(formatCompact(9999)).toBe('9,999')
    expect(formatCompact(12_300).toLowerCase()).toBe('12.3k')
  })

  it('formats durations in minutes, hours and days', () => {
    expect(formatDuration(0)).toBe('0 min')
    expect(formatDuration(42.4)).toBe('42 min')
    expect(formatDuration(65)).toBe('1 h 05 min')
    expect(formatDuration(120)).toBe('2 h')
    expect(formatDuration(1440 * 3 + 240)).toBe('76 h')
    expect(formatDuration(60 * 1204)).toBe('1,204 h')
    expect(formatDuration(-5)).toBe('0 min')
  })

  it('pluralises counts', () => {
    expect(formatPlays(1)).toBe('1 play')
    expect(formatPlays(0)).toBe('0 plays')
    expect(formatPlays(1234)).toBe('1,234 plays')
    expect(plural(1, 'day')).toBe('1 day')
    expect(plural(2, 'person', 'people')).toBe('2 people')
    expect(capitalize('post-punk')).toBe('Post-punk')
  })

  it('uses three-letter months everywhere', () => {
    expect(formatShortDate('2026-09-04')).toBe('4 Sep')
    expect(formatShortDate('2026-09-04', { year: true })).toBe('4 Sep 2026')
    expect(formatMonth('2026-09-01')).toBe('Sep 2026')
  })

  it('formats track length as m:ss', () => {
    expect(formatTrackLength(187_000)).toBe('3:07')
    expect(formatTrackLength(59_400)).toBe('0:59')
  })

  it('formats percentages and deltas', () => {
    expect(formatPercent(0.4567)).toBe('46%')
    expect(formatPercent(0.4567, 1)).toBe('45.7%')
    expect(relativeChange(125, 100)).toBeCloseTo(0.25)
    expect(relativeChange(10, 0)).toBeNull()
    expect(relativeChange(10, null)).toBeNull()
    expect(formatDelta(0.253)).toBe('+25%')
    expect(formatDelta(-0.1)).toBe('−10%')
    expect(formatDelta(0.001)).toBe('±0%')
    expect(formatDelta(null)).toBe('–')
  })

  it('round-trips local ISO dates', () => {
    const d = parseIsoDate('2026-03-14')
    expect(d.getFullYear()).toBe(2026)
    expect(d.getMonth()).toBe(2)
    expect(d.getDate()).toBe(14)
    expect(toIsoDate(d)).toBe('2026-03-14')
  })

  it('formats hours and relative times', () => {
    expect(formatHour(7)).toBe('07:00')
    expect(formatHour(24)).toBe('00:00')
    const now = new Date('2026-12-31T12:00:00')
    expect(formatRelative(new Date('2026-12-31T11:59:40'), now)).toBe('just now')
    expect(formatRelative(new Date('2026-12-31T11:55:00'), now)).toBe('5 min ago')
    expect(formatRelative(new Date('2026-12-31T09:00:00'), now)).toBe('3 h ago')
    expect(formatRelative(new Date('2026-12-30T09:00:00'), now)).toBe('yesterday')
    expect(formatRelative(new Date('2026-12-27T09:00:00'), now)).toBe('4 days ago')
  })

  it('extracts first names', () => {
    expect(firstName('  Jamie Lark ')).toBe('Jamie')
  })
})
