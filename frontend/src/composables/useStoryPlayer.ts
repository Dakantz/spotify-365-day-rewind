import { computed, onScopeDispose, ref, toValue, watch, type MaybeRefOrGetter } from 'vue'

export interface StoryPlayerOptions {
  /** number of slides */
  count: MaybeRefOrGetter<number>
  /** how long slide `i` stays up, in ms */
  durationFor?: (index: number) => number
  /** called when the user leaves the story (Esc, swipe down, close button) */
  onClose?: () => void
  /** timer resolution in ms */
  tick?: number
}

export const DEFAULT_SLIDE_MS = 7000

/**
 * Story playback state machine: auto-advance with per-slide durations, manual
 * next/prev, pause (manual toggle or press-and-hold), and close.
 * Time is accumulated per tick so it can be driven by fake timers in tests.
 */
export function useStoryPlayer(opts: StoryPlayerOptions) {
  const tick = opts.tick ?? 100
  const durationFor = opts.durationFor ?? (() => DEFAULT_SLIDE_MS)

  const index = ref(0)
  const elapsed = ref(0)
  const manualPause = ref(false)
  const held = ref(false)
  const hidden = ref(false)
  const finished = ref(false)
  const closed = ref(false)

  const count = computed(() => Math.max(0, toValue(opts.count)))
  const duration = computed(() => Math.max(1000, durationFor(index.value)))
  const progress = computed(() => Math.min(1, elapsed.value / duration.value))
  const paused = computed(() => manualPause.value || held.value)
  const isFirst = computed(() => index.value === 0)
  const isLast = computed(() => index.value >= count.value - 1)

  function goTo(i: number): void {
    if (count.value === 0) return
    index.value = Math.min(Math.max(i, 0), count.value - 1)
    elapsed.value = 0
    finished.value = false
  }

  /** Next slide. On the last slide this is a no-op: leaving takes an explicit close. */
  function next(): void {
    if (isLast.value) return
    goTo(index.value + 1)
  }

  function prev(): void {
    if (isFirst.value) {
      elapsed.value = 0
      finished.value = false
      return
    }
    goTo(index.value - 1)
  }

  function pause(): void {
    manualPause.value = true
  }
  function resume(): void {
    manualPause.value = false
  }
  function togglePause(): void {
    manualPause.value = !manualPause.value
  }
  function hold(): void {
    held.value = true
  }
  function release(): void {
    held.value = false
  }

  function close(): void {
    if (closed.value) return
    closed.value = true
    stop()
    opts.onClose?.()
  }

  function step(): void {
    if (paused.value || hidden.value || finished.value || count.value === 0) return
    elapsed.value += tick
    if (elapsed.value >= duration.value) {
      if (isLast.value) {
        elapsed.value = duration.value
        finished.value = true
      } else {
        goTo(index.value + 1)
      }
    }
  }

  let timer: ReturnType<typeof setInterval> | null = setInterval(step, tick)
  function stop(): void {
    if (timer) clearInterval(timer)
    timer = null
  }

  const onVisibility = () => {
    hidden.value = document.visibilityState === 'hidden'
  }
  if (typeof document !== 'undefined') document.addEventListener('visibilitychange', onVisibility)

  // keep the index valid when slides change (e.g. switching years)
  watch(count, () => goTo(0))

  onScopeDispose(() => {
    stop()
    if (typeof document !== 'undefined')
      document.removeEventListener('visibilitychange', onVisibility)
  })

  return {
    index,
    elapsed,
    progress,
    duration,
    paused,
    held,
    finished,
    closed,
    isFirst,
    isLast,
    goTo,
    next,
    prev,
    pause,
    resume,
    togglePause,
    hold,
    release,
    close,
  }
}

export type StoryPlayer = ReturnType<typeof useStoryPlayer>
