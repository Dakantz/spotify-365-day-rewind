/** vue-query wrappers for the stats endpoints, keyed by their params. */
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import { computed, toValue, type MaybeRefOrGetter } from 'vue'
import { api } from '@/api/client'
import type { ListParams, RangeParams, Scale } from '@/api/types'

type P<T> = MaybeRefOrGetter<T>

const base = { placeholderData: keepPreviousData, staleTime: 60_000 } as const

export const useSummary = (p: P<RangeParams>) =>
  useQuery({ queryKey: ['summary', p], queryFn: () => api.summary(toValue(p)), ...base })

export const useTimeline = (p: P<RangeParams & { scale: Scale }>) =>
  useQuery({ queryKey: ['timeline', p], queryFn: () => api.timeline(toValue(p)), ...base })

export type TopKind = 'tracks' | 'artists' | 'albums' | 'genres'

export const useTopTracks = (p: P<ListParams>, enabled: P<boolean> = true) =>
  useQuery({
    queryKey: ['top', 'tracks', p],
    queryFn: () => api.topTracks(toValue(p)),
    enabled: computed(() => toValue(enabled)),
    ...base,
  })
export const useTopArtists = (p: P<ListParams>, enabled: P<boolean> = true) =>
  useQuery({
    queryKey: ['top', 'artists', p],
    queryFn: () => api.topArtists(toValue(p)),
    enabled: computed(() => toValue(enabled)),
    ...base,
  })
export const useTopAlbums = (p: P<ListParams>, enabled: P<boolean> = true) =>
  useQuery({
    queryKey: ['top', 'albums', p],
    queryFn: () => api.topAlbums(toValue(p)),
    enabled: computed(() => toValue(enabled)),
    ...base,
  })
export const useTopGenres = (p: P<ListParams>, enabled: P<boolean> = true) =>
  useQuery({
    queryKey: ['top', 'genres', p],
    queryFn: () => api.topGenres(toValue(p)),
    enabled: computed(() => toValue(enabled)),
    ...base,
  })

export const useRecent = (limit = 10) =>
  useQuery({
    queryKey: ['recent', limit],
    queryFn: () => api.recent({ limit }),
    refetchInterval: 60_000,
  })

export const useNowPlaying = () =>
  useQuery({ queryKey: ['now-playing'], queryFn: () => api.nowPlaying(), refetchInterval: 30_000 })

export const useRhythm = (p: P<RangeParams>) =>
  useQuery({ queryKey: ['rhythm', p], queryFn: () => api.rhythm(toValue(p)), ...base })

export const useCalendar = (year: P<number>, tz: string) =>
  useQuery({
    queryKey: ['calendar', year, tz],
    queryFn: () => api.calendar({ year: toValue(year), tz }),
    ...base,
  })

export const useStreaks = (tz: string) =>
  useQuery({ queryKey: ['streaks', tz], queryFn: () => api.streaks({ tz }), staleTime: 60_000 })

export const useDiscoveries = (p: P<RangeParams & { limit?: number }>) =>
  useQuery({ queryKey: ['discoveries', p], queryFn: () => api.discoveries(toValue(p)), ...base })

export const useRepeats = (p: P<RangeParams & { limit?: number }>) =>
  useQuery({ queryKey: ['repeats', p], queryFn: () => api.repeats(toValue(p)), ...base })

export const useArtistDetail = (id: P<string>, p: P<RangeParams>) =>
  useQuery({
    queryKey: ['artist', id, p],
    queryFn: () => api.artist(toValue(id), toValue(p)),
    enabled: computed(() => !!toValue(id)),
    ...base,
  })
