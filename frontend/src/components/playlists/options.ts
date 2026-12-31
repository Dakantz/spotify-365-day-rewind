import type { IconName } from '@/components/ui/icons'
import type { PlaylistFilter, PlaylistMode, PlaylistParams, RefreshInterval } from '@/api/types'

const DAY = 86_400_000

export type WizardMode = 'top' | 'upbeat' | 'chill' | 'blend' | 'rediscover' | 'recommendations'

export interface ModeOption {
  value: WizardMode
  title: string
  text: string
  icon: IconName
  tone: 'green' | 'coral' | 'yellow' | 'lilac' | 'pink' | 'ink'
  mode: PlaylistMode
  filtering: PlaylistFilter
}

export const MODE_OPTIONS: ModeOption[] = [
  {
    value: 'top',
    title: 'Top',
    text: 'Your most played tracks.',
    icon: 'flame',
    tone: 'green',
    mode: 'TOP',
    filtering: 'TOP',
  },
  {
    value: 'upbeat',
    title: 'Upbeat',
    text: 'Your top tracks with the most energy.',
    icon: 'bolt',
    tone: 'yellow',
    mode: 'TOP',
    filtering: 'TOP_UPBEAT',
  },
  {
    value: 'chill',
    title: 'Chill',
    text: 'Your top tracks, calm and mellow.',
    icon: 'leaf',
    tone: 'lilac',
    mode: 'TOP',
    filtering: 'TOP_CHILL',
  },
  {
    value: 'blend',
    title: 'Blend with friends',
    text: 'Mix your favourites with people you pick.',
    icon: 'users',
    tone: 'coral',
    mode: 'COLLABORATIVE',
    filtering: 'TOP',
  },
  {
    value: 'rediscover',
    title: 'Rediscover',
    text: 'Old favourites you have not played lately.',
    icon: 'rewind',
    tone: 'pink',
    mode: 'REDISCOVER',
    filtering: 'TOP',
  },
  {
    value: 'recommendations',
    title: 'Recommendations',
    text: 'New tracks based on what you love.',
    icon: 'sparkle',
    tone: 'ink',
    mode: 'RECOMMENDATIONS',
    filtering: 'TOP',
  },
]

export const TIMESPAN_OPTIONS = [
  { value: 28 * DAY, label: '4 weeks' },
  { value: 182 * DAY, label: '6 months' },
  { value: 365 * DAY, label: 'Year' },
  { value: 3650 * DAY, label: 'All time' },
] as const

export const REFRESH_OPTIONS: { value: RefreshInterval; label: string }[] = [
  { value: 'DAILY', label: 'Daily' },
  { value: 'WEEKLY', label: 'Weekly' },
  { value: 'MONTHLY', label: 'Monthly' },
  { value: 'NEVER', label: 'Never' },
]

export function modeOf(params: Pick<PlaylistParams, 'mode' | 'filtering'>): ModeOption {
  return (
    MODE_OPTIONS.find((m) => m.mode === params.mode && m.filtering === params.filtering) ??
    MODE_OPTIONS.find((m) => m.mode === params.mode) ??
    MODE_OPTIONS[0]!
  )
}

export function timespanLabel(ms: number): string {
  const best = [...TIMESPAN_OPTIONS].sort(
    (a, b) => Math.abs(a.value - ms) - Math.abs(b.value - ms),
  )[0]
  return best?.label ?? `${Math.round(ms / DAY)} days`
}

export function refreshLabel(r: RefreshInterval): string {
  return REFRESH_OPTIONS.find((o) => o.value === r)?.label ?? r
}
