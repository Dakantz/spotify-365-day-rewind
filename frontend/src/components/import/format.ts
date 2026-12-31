import type { ImportState, ImportStatus } from '@/api/types'
import { formatShortDate } from '@/utils/format'

/** The backend sends naive UTC timestamps ("2026-11-30T21:03:44"). */
export function parseUtc(value: string): Date {
  return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(value) ? value : `${value}Z`)
}

/** 1536 → "1.5 KB" */
export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  const units = ['KB', 'MB', 'GB']
  let v = bytes / 1024
  let u = 0
  while (v >= 1024 && u < units.length - 1) {
    v /= 1024
    u++
  }
  return `${v >= 100 ? Math.round(v) : v.toFixed(1)} ${units[u]}`
}

export const STATE_LABEL: Record<ImportState, string> = {
  queued: 'Waiting in line',
  resolving: 'Matching tracks',
  importing: 'Saving plays',
  done: 'Done',
  failed: 'Failed',
}

/** "2 Mar 2016 – 30 Nov 2026" or null */
export function importRange(s: Pick<ImportStatus, 'first_play' | 'last_play'>): string | null {
  if (!s.first_play || !s.last_play) return null
  return `${formatShortDate(parseUtc(s.first_play), { year: true })} – ${formatShortDate(parseUtc(s.last_play), { year: true })}`
}
