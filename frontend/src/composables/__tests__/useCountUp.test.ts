import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, h, nextTick, ref } from 'vue'
import { mount } from '@vue/test-utils'
import { easeOut, useCountUp } from '../useCountUp'

describe('useCountUp', () => {
  beforeEach(() =>
    vi.useFakeTimers({
      toFake: [
        'setTimeout',
        'clearTimeout',
        'requestAnimationFrame',
        'cancelAnimationFrame',
        'performance',
        'Date',
      ],
    }),
  )
  afterEach(() => vi.useRealTimers())

  it('eases from 0 to 1', () => {
    expect(easeOut(0)).toBe(0)
    expect(easeOut(1)).toBe(1)
    expect(easeOut(2)).toBe(1)
    expect(easeOut(0.5)).toBeGreaterThan(0.5)
  })

  it('counts up to the target and follows changes', async () => {
    const target = ref(1000)
    let value!: ReturnType<typeof useCountUp>
    mount(
      defineComponent({
        setup() {
          value = useCountUp(target, { duration: 500 })
          return () => h('span', Math.round(value.value))
        },
      }),
    )
    expect(value.value).toBe(0)
    vi.advanceTimersByTime(250)
    expect(value.value).toBeGreaterThan(0)
    expect(value.value).toBeLessThan(1000)
    vi.advanceTimersByTime(600)
    expect(value.value).toBe(1000)
    target.value = 50
    await nextTick()
    vi.advanceTimersByTime(1000)
    expect(value.value).toBe(50)
  })

  it('jumps straight to the value under reduced motion', () => {
    const original = window.matchMedia
    window.matchMedia = ((q: string) => ({
      ...original(q),
      matches: q.includes('reduce'),
    })) as typeof window.matchMedia
    let value!: ReturnType<typeof useCountUp>
    mount(defineComponent({ setup: () => ((value = useCountUp(ref(42))), () => h('i')) }))
    expect(value.value).toBe(42)
    window.matchMedia = original
  })
})
