import { onBeforeUnmount, onMounted, ref, type Ref } from 'vue'

/** Observe an element's content-box width/height. */
export function useElementSize(
  el: Ref<HTMLElement | null>,
  fallback = { width: 640, height: 240 },
) {
  const width = ref(fallback.width)
  const height = ref(fallback.height)
  let ro: ResizeObserver | null = null
  onMounted(() => {
    if (!el.value) return
    const rect = el.value.getBoundingClientRect()
    if (rect.width) width.value = rect.width
    if (rect.height) height.value = rect.height
    if (typeof ResizeObserver === 'undefined') return
    ro = new ResizeObserver(([entry]) => {
      if (!entry) return
      width.value = entry.contentRect.width || width.value
      height.value = entry.contentRect.height || height.value
    })
    ro.observe(el.value)
  })
  onBeforeUnmount(() => ro?.disconnect())
  return { width, height }
}
