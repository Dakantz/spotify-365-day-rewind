/**
 * App-wide context shared through provide/inject (set up once in the app shell):
 * - `hasPlays`: whether the user has any plays at all (null while unknown), so empty
 *   states can tell "brand new account" apart from "nothing in this period".
 * - `outage`: several queries failed because the API is unreachable; the shell shows
 *   one page-level error and the individual sections stay quiet.
 */
import { useQueryClient, type Query } from '@tanstack/vue-query'
import {
  computed,
  inject,
  onScopeDispose,
  provide,
  ref,
  type ComputedRef,
  type InjectionKey,
} from 'vue'
import { ApiError, isSpotifyError } from '@/api/client'
import { useMe } from './useMe'

export interface Outage {
  active: ComputedRef<boolean>
  retrying: ComputedRef<boolean>
  retry: () => void
}

const HAS_PLAYS: InjectionKey<ComputedRef<boolean | null>> = Symbol('has-plays')
const OUTAGE: InjectionKey<Outage> = Symbol('outage')

/** exported for component tests only */
export const HAS_PLAYS_KEY = HAS_PLAYS

/** Errors that mean "our server is down / unreachable" (not 404s, not Spotify). */
export function isOutageError(error: unknown): boolean {
  if (error instanceof TypeError) return true
  return error instanceof ApiError && error.status >= 500 && !isSpotifyError(error)
}

/** How many failing queries make it an outage rather than one broken section. */
export const OUTAGE_THRESHOLD = 2

export function provideAppContext() {
  const me = useMe()
  const hasPlays = computed<boolean | null>(() =>
    me.data.value ? me.data.value.total_plays > 0 : null,
  )
  provide(HAS_PLAYS, hasPlays)

  const client = useQueryClient()
  const cache = client.getQueryCache()
  const failing = ref(0)
  const fetching = ref(false)
  const isFailing = (q: Query) =>
    q.state.status === 'error' && q.getObserversCount() > 0 && isOutageError(q.state.error)
  const recount = () => {
    const all = cache.getAll().filter(isFailing)
    failing.value = all.length
    fetching.value = all.some((q) => q.state.fetchStatus === 'fetching')
  }
  const unsubscribe = cache.subscribe(recount)
  onScopeDispose(unsubscribe)
  recount()

  const outage: Outage = {
    active: computed(() => failing.value >= OUTAGE_THRESHOLD),
    retrying: computed(() => fetching.value),
    retry: () => {
      void client.refetchQueries({ predicate: isFailing })
    },
  }
  provide(OUTAGE, outage)
  return { hasPlays, outage }
}

export function useHasPlays(): ComputedRef<boolean | null> {
  return inject(
    HAS_PLAYS,
    computed(() => null),
    true,
  )
}

const NO_OUTAGE: Outage = {
  active: computed(() => false),
  retrying: computed(() => false),
  retry: () => {},
}

export function useOutage(): Outage {
  return inject(OUTAGE, NO_OUTAGE)
}
