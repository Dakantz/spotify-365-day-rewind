/** Number / time / date formatting helpers. All output is sentence case and locale-aware. */

const LOCALE = 'en-GB'

const intFmt = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 0 })
const compactFmt = new Intl.NumberFormat(LOCALE, { notation: 'compact', maximumFractionDigits: 1 })

/** 12345.6 → "12,346" */
export function formatNumber(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return '0'
  return intFmt.format(Math.round(value))
}

/** 12345 → "12.3K" */
export function formatCompact(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return '0'
  if (Math.abs(value) < 10_000) return formatNumber(value)
  return compactFmt.format(value)
}

/** Minutes → "1 h 05 min" / "42 min" / "3 d 4 h". */
export function formatDuration(minutes: number | null | undefined): string {
  if (minutes == null || !Number.isFinite(minutes) || minutes <= 0) return '0 min'
  const total = Math.round(minutes)
  if (total < 60) return `${total} min`
  const days = Math.floor(total / 1440)
  const hours = Math.floor((total % 1440) / 60)
  const mins = total % 60
  if (days > 0) return hours > 0 ? `${days} d ${hours} h` : `${days} d`
  return mins > 0 ? `${hours} h ${String(mins).padStart(2, '0')} min` : `${hours} h`
}

/** Milliseconds → "3:07" */
export function formatTrackLength(ms: number): string {
  const totalSeconds = Math.max(0, Math.round(ms / 1000))
  const m = Math.floor(totalSeconds / 60)
  const s = totalSeconds % 60
  return `${m}:${String(s).padStart(2, '0')}`
}

/** 0.4567 → "46%" */
export function formatPercent(share: number | null | undefined, digits = 0): string {
  if (share == null || !Number.isFinite(share)) return '0%'
  return `${(share * 100).toFixed(digits)}%`
}

/**
 * Relative change between current and previous, or null when it can't be computed.
 * Returns a fraction, e.g. 0.25 for +25 %.
 */
export function relativeChange(
  current: number,
  previous: number | null | undefined,
): number | null {
  if (previous == null || !Number.isFinite(previous) || previous <= 0) return null
  return (current - previous) / previous
}

/** 0.253 → "+25%", -0.1 → "−10%" */
export function formatDelta(change: number | null): string {
  if (change == null) return '–'
  const pct = Math.round(change * 100)
  if (pct === 0) return '±0%'
  return pct > 0 ? `+${pct}%` : `−${Math.abs(pct)}%`
}

/** Parse an ISO date (YYYY-MM-DD) as a *local* calendar date. */
export function parseIsoDate(value: string): Date {
  const [y, m, d] = value.slice(0, 10).split('-').map(Number)
  return new Date(y ?? 1970, (m ?? 1) - 1, d ?? 1)
}

/** Local date → "YYYY-MM-DD" */
export function toIsoDate(date: Date): string {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

function toDate(value: string | Date): Date {
  if (value instanceof Date) return value
  return value.length === 10 ? parseIsoDate(value) : new Date(value)
}

/** "14 March 2026" */
export function formatDate(value: string | Date, opts: { year?: boolean } = {}): string {
  return toDate(value).toLocaleDateString(LOCALE, {
    day: 'numeric',
    month: 'long',
    ...(opts.year === false ? {} : { year: 'numeric' }),
  })
}

/** "14 Mar" */
export function formatShortDate(value: string | Date): string {
  return toDate(value).toLocaleDateString(LOCALE, { day: 'numeric', month: 'short' })
}

/** "Saturday" */
export function formatWeekday(value: string | Date): string {
  return toDate(value).toLocaleDateString(LOCALE, { weekday: 'long' })
}

/** "Mar 2026" */
export function formatMonth(value: string | Date): string {
  return toDate(value).toLocaleDateString(LOCALE, { month: 'short', year: 'numeric' })
}

export const WEEKDAYS = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
] as const
export const WEEKDAYS_SHORT = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'] as const

/** 0..23 → "00:00" style */
export function formatHour(hour: number): string {
  return `${String(((hour % 24) + 24) % 24).padStart(2, '0')}:00`
}

/** "just now", "5 min ago", "3 h ago", "2 days ago", or a date. */
export function formatRelative(value: string | Date, now: Date = new Date()): string {
  const date = toDate(value)
  const diff = Math.max(0, now.getTime() - date.getTime())
  const minutes = Math.floor(diff / 60_000)
  if (minutes < 1) return 'just now'
  if (minutes < 60) return `${minutes} min ago`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} h ago`
  const days = Math.floor(hours / 24)
  if (days === 1) return 'yesterday'
  if (days < 7) return `${days} days ago`
  return formatDate(date, { year: date.getFullYear() !== now.getFullYear() })
}

/** "Alex" from "Alex Example" */
export function firstName(name: string): string {
  return name.trim().split(/\s+/)[0] ?? name
}
