import { inject, type InjectionKey } from 'vue'
import type { Rewind } from '@/api/types'
import { daysBetween } from '@/utils/period'

/** What the story covers, so slides can say "this year" vs "in the last 4 weeks". */
export interface StoryScope {
  /** calendar year when the rewind covers exactly one year */
  year: number | null
  /** "the year" / "the last 4 weeks" / "these 45 days" */
  noun: string
  /** "this year" / "in the last 4 weeks" */
  phrase: string
}

export const STORY_SCOPE: InjectionKey<StoryScope> = Symbol('story-scope')

export function scopeOf(rewind: Pick<Rewind, 'start' | 'end'>): StoryScope {
  const start = new Date(rewind.start)
  const end = new Date(rewind.end)
  const days = Math.max(1, daysBetween(start, end))
  const isYear = start.getMonth() === 0 && start.getDate() === 1 && days >= 365 && days <= 366
  if (isYear) return { year: start.getFullYear(), noun: 'the year', phrase: 'this year' }
  if (days === 28) return { year: null, noun: 'the last 4 weeks', phrase: 'in the last 4 weeks' }
  if (days === 30 || days === 31)
    return { year: null, noun: 'the last 30 days', phrase: 'in the last 30 days' }
  return { year: null, noun: `these ${days} days`, phrase: `in these ${days} days` }
}

export function useStoryScope(): StoryScope {
  return inject(STORY_SCOPE, { year: null, noun: 'the period', phrase: 'in this period' })
}
