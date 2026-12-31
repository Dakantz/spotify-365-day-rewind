import { onBeforeUnmount, ref, watch, type Ref } from 'vue'
import { useReducedMotion } from './useReducedMotion'

const raf: (cb: FrameRequestCallback) => number =
  typeof requestAnimationFrame === 'function'
    ? (cb) => requestAnimationFrame(cb)
    : (cb) => setTimeout(() => cb(Date.now()), 16) as unknown as number
const caf: (id: number) => void =
  typeof cancelAnimationFrame === 'function'
    ? (id) => cancelAnimationFrame(id)
    : (id) => clearTimeout(id)

/** easeOutCubic */
export function easeOut(t: number): number {
  return 1 - Math.pow(1 - Math.min(Math.max(t, 0), 1), 3)
}

/**
 * Animate a number from 0 to `target` over `duration` ms. Jumps straight to the
 * target when reduced motion is requested.
 */
export function useCountUp(
  target: Ref<number> | (() => number),
  opts: { duration?: number; delay?: number } = {},
): Ref<number> {
  const duration = opts.duration ?? 1400
  const reduced = useReducedMotion()
  const value = ref(0)
  let frame = 0

  const getTarget = () => (typeof target === 'function' ? target() : target.value)

  function run(to: number) {
    caf(frame)
    if (reduced.value || duration <= 0) {
      value.value = to
      return
    }
    let start: number | null = null
    const delay = opts.delay ?? 0
    const step = (now: number) => {
      start ??= now + delay
      const t = (now - start) / duration
      value.value = to * easeOut(t)
      if (t < 1) frame = raf(step)
      else value.value = to
    }
    frame = raf(step)
  }

  watch(getTarget, run, { immediate: true })
  onBeforeUnmount(() => caf(frame))
  return value
}
