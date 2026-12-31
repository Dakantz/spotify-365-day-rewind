/** Period presets used by the big segmented switcher, and their date ranges. */

export type PeriodKey = '4w' | '6m' | '1y' | 'all' | 'custom'

export interface PeriodOption {
  key: PeriodKey
  label: string
  short: string
}

export const PERIOD_OPTIONS: readonly PeriodOption[] = [
  { key: '4w', label: '4 weeks', short: '4w' },
  { key: '6m', label: '6 months', short: '6m' },
  { key: '1y', label: 'Year', short: '1y' },
  { key: 'all', label: 'All time', short: 'All' },
  { key: 'custom', label: 'Custom', short: 'Custom' },
]

export interface DateRangeValue {
  /** inclusive start, local midnight */
  from: Date
  /** exclusive end, local midnight */
  to: Date
}

const PRESET_DAYS: Record<Exclude<PeriodKey, 'all' | 'custom'>, number> = {
  '4w': 28,
  '6m': 182,
  '1y': 365,
}

/** Earliest date used for "all time" when the first play is unknown. */
export const ALL_TIME_START = new Date(2015, 0, 1)

export function startOfDay(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate())
}

export function addDays(date: Date, days: number): Date {
  const d = new Date(date)
  d.setDate(d.getDate() + days)
  return d
}

/** Whole days between two local dates (b - a). */
export function daysBetween(a: Date, b: Date): number {
  return Math.round((startOfDay(b).getTime() - startOfDay(a).getTime()) / 86_400_000)
}

/**
 * Resolve a period to a day-aligned range ending at the end of today, so that
 * query keys stay stable during the day.
 */
export function periodRange(
  key: PeriodKey,
  opts: { now?: Date; firstPlay?: Date | null; custom?: { from: Date; to: Date } | null } = {},
): DateRangeValue {
  const now = opts.now ?? new Date()
  const to = addDays(startOfDay(now), 1)
  if (key === 'all') {
    const first = opts.firstPlay ? startOfDay(opts.firstPlay) : ALL_TIME_START
    return { from: first < to ? first : addDays(to, -1), to }
  }
  if (key === 'custom') {
    if (!opts.custom) return periodRange('4w', { now })
    const from = startOfDay(opts.custom.from)
    // custom "to" is an inclusive calendar day in the UI
    const end = addDays(startOfDay(opts.custom.to), 1)
    return end > from
      ? { from, to: end }
      : { from: startOfDay(opts.custom.to), to: addDays(from, 1) }
  }
  return { from: addDays(to, -PRESET_DAYS[key]), to }
}

/** Scale that gives a readable number of timeline buckets. */
export function timelineScale(range: DateRangeValue): 'day' | 'week' | 'month' {
  const days = daysBetween(range.from, range.to)
  if (days <= 62) return 'day'
  if (days <= 400) return 'week'
  return 'month'
}

/** The user's IANA time zone (falls back to UTC). */
export function localTimeZone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
  } catch {
    return 'UTC'
  }
}

/** Range → query params for the API. */
export function rangeToParams(range: DateRangeValue): { from: string; to: string } {
  return { from: range.from.toISOString(), to: range.to.toISOString() }
}

/** Human label for a range, e.g. "1 Dec – 28 Dec 2026". */
export function describeRange(range: DateRangeValue): string {
  const last = addDays(range.to, -1)
  const sameYear = range.from.getFullYear() === last.getFullYear()
  const f = range.from.toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    ...(sameYear ? {} : { year: 'numeric' }),
  })
  const t = last.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
  return `${f} – ${t}`
}
