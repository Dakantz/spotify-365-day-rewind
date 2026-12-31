import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import type { SlideKind } from '@/api/types'
import { ALL_SLIDES, FULL_REWIND } from '@/mocks/fixtures'
import StoryPlayer from '../story/StoryPlayer.vue'
import { SLIDE_COMPONENTS } from '../story/slides'
import { SLIDE_THEMES, slideImages } from '../story/slideTheme'
import { mountWithApp } from './helpers'

const KINDS: SlideKind[] = [
  'intro',
  'minutes',
  'top_artist',
  'top_artists',
  'top_track',
  'top_tracks',
  'genres',
  'persona',
  'peak_day',
  'streak',
  'discoveries',
  'on_repeat',
  'outro',
]

describe('story slides', () => {
  it('fixtures and registry cover every slide kind', () => {
    expect(ALL_SLIDES.map((s) => s.kind)).toEqual(KINDS)
    expect(Object.keys(SLIDE_COMPONENTS).sort()).toEqual([...KINDS].sort())
    expect(Object.keys(SLIDE_THEMES).sort()).toEqual([...KINDS].sort())
  })

  it.each(ALL_SLIDES.map((s) => [s.kind, s] as const))('renders the %s slide', (_kind, slide) => {
    const { wrapper } = mountWithApp(SLIDE_COMPONENTS[slide.kind], {
      props: { slide, title: 'Your 2026 on repeat' } as never,
    })
    expect(wrapper.find('.s-wrap').exists()).toBe(true)
    expect(wrapper.text().length).toBeGreaterThan(5)
    expect(wrapper.html()).not.toContain('NaN')
    expect(wrapper.html()).not.toContain('undefined')
  })

  it('lists artwork to preload', () => {
    expect(slideImages(ALL_SLIDES.find((s) => s.kind === 'top_artists'))).toHaveLength(5)
    expect(slideImages(ALL_SLIDES[0])).toEqual([])
    expect(slideImages(undefined)).toEqual([])
  })
})

describe('StoryPlayer', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  function setup() {
    const { wrapper } = mountWithApp(StoryPlayer, {
      props: { rewind: FULL_REWIND },
      attachTo: document.body,
    })
    const root = () => wrapper.get('[data-testid=story]')
    return { wrapper, root }
  }

  it('starts on the intro and auto-advances after the slide duration', async () => {
    const { wrapper, root } = setup()
    expect(root().attributes('data-kind')).toBe('intro')
    expect(wrapper.findAll('.progress__seg')).toHaveLength(ALL_SLIDES.length)
    vi.advanceTimersByTime(SLIDE_THEMES.intro.ms)
    await nextTick()
    expect(root().attributes('data-kind')).toBe('minutes')
    wrapper.unmount()
  })

  it('handles keyboard: arrows, space to pause, escape to close', async () => {
    const { wrapper, root } = setup()
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight' }))
    await nextTick()
    expect(root().attributes('data-index')).toBe('1')
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft' }))
    await nextTick()
    expect(root().attributes('data-index')).toBe('0')
    window.dispatchEvent(new KeyboardEvent('keydown', { key: ' ' }))
    await nextTick()
    expect(root().classes()).toContain('is-paused')
    vi.advanceTimersByTime(20_000)
    await nextTick()
    expect(root().attributes('data-index')).toBe('0')
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    expect(wrapper.emitted('close')).toHaveLength(1)
    wrapper.unmount()
  })

  it('navigates with buttons and closes from the close button', async () => {
    const { wrapper, root } = setup()
    await wrapper.get('[data-testid=story-next]').trigger('click')
    await wrapper.get('[data-testid=story-next]').trigger('click')
    expect(root().attributes('data-index')).toBe('2')
    await wrapper.get('[data-testid=story-prev]').trigger('click')
    expect(root().attributes('data-index')).toBe('1')
    await wrapper.get('[data-testid=story-pause]').trigger('click')
    expect(root().classes()).toContain('is-paused')
    await wrapper.get('[data-testid=story-close]').trigger('click')
    expect(wrapper.emitted('close')).toHaveLength(1)
    wrapper.unmount()
  })

  it('pausing never freezes entrance animations (slides opened while paused stay visible)', async () => {
    const css = (await import('../story/story.css?raw')).default
    expect(css).not.toMatch(/animation-play-state/)
  })

  it('announces only user navigation and stays on the last slide', async () => {
    const { wrapper, root } = setup()
    const live = () => wrapper.get('[data-testid=story-announce]').text()
    vi.advanceTimersByTime(SLIDE_THEMES.intro.ms)
    await nextTick()
    expect(root().attributes('data-index')).toBe('1')
    expect(live()).toBe('')
    await wrapper.get('[data-testid=story-next]').trigger('click')
    expect(live()).toMatch(/^Slide 3 of \d+: Your top artist/)
    for (let i = 0; i < 20; i++)
      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight' }))
    await nextTick()
    expect(root().attributes('data-kind')).toBe('outro')
    expect(wrapper.get('[data-testid=story-next]').attributes('disabled')).toBeDefined()
    expect(wrapper.emitted('close')).toBeUndefined()
    wrapper.unmount()
  })

  it('arrow keys inside the period picker do not change slides', async () => {
    const { wrapper, root } = setup()
    await wrapper.setProps({
      period: '2026',
      periods: [
        { value: 'recent', label: 'Last 4 weeks' },
        { value: '2026', label: '2026' },
      ],
    })
    wrapper
      .get('select')
      .element.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }))
    await nextTick()
    expect(root().attributes('data-index')).toBe('0')
    wrapper.unmount()
  })

  it('emits a period change from the picker', async () => {
    const { wrapper } = mountWithApp(StoryPlayer, {
      props: {
        rewind: FULL_REWIND,
        period: '2026',
        periods: [
          { value: 'recent', label: 'Last 30 days' },
          { value: '2026', label: '2026' },
        ],
      },
    })
    await wrapper.get('select').setValue('recent')
    expect(wrapper.emitted('update:period')?.[0]).toEqual(['recent'])
    wrapper.unmount()
  })
})
