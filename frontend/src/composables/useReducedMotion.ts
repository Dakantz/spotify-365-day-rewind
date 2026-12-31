import { onBeforeUnmount, ref, type Ref } from 'vue'

/** Reactive `prefers-reduced-motion: reduce`. */
export function useReducedMotion(): Ref<boolean> {
  const reduced = ref(false)
  if (typeof matchMedia !== 'function') return reduced
  const mq = matchMedia('(prefers-reduced-motion: reduce)')
  reduced.value = mq.matches
  const onChange = (e: MediaQueryListEvent) => (reduced.value = e.matches)
  mq.addEventListener?.('change', onChange)
  onBeforeUnmount(() => mq.removeEventListener?.('change', onChange))
  return reduced
}
