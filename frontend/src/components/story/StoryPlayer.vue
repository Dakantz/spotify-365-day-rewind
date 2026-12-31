<script setup lang="ts">
/**
 * Full-screen story player for a Rewind. Tap right/left to navigate, hold or press
 * space to pause, arrows for keyboard navigation, Esc or swipe down to close.
 *
 * Layout: header (progress, title, picker, pause/close) · stage · footer (paused pill,
 * prev/next). The slide is scaled down to fit the stage, so nothing scrolls (swipes stay
 * swipes) and controls never sit on top of content.
 */
import { computed, nextTick, onBeforeUnmount, onMounted, provide, ref, watch } from 'vue'
import type { Rewind, Slide } from '@/api/types'
import BaseButton from '@/components/ui/BaseButton.vue'
import WaveBackground from '@/components/ui/WaveBackground.vue'
import { useStoryPlayer } from '@/composables/useStoryPlayer'
import { scopeOf, STORY_SCOPE } from './context'
import StoryProgress from './StoryProgress.vue'
import { slideImages, slideLabel, themeFor } from './slideTheme'
import { SLIDE_COMPONENTS } from './slides'
import './story.css'

const props = withDefaults(
  defineProps<{
    rewind: Rewind
    periods?: { value: string; label: string }[]
    period?: string
    /** header title; defaults to the rewind's own title */
    heading?: string
  }>(),
  { periods: () => [], period: '', heading: '' },
)
const emit = defineEmits<{ close: []; 'update:period': [value: string] }>()

const slides = computed(() => props.rewind.slides)
const title = computed(() => props.heading || props.rewind.title)
// the player is re-keyed per period, so the scope can be computed once
provide(STORY_SCOPE, scopeOf(props.rewind))
const player = useStoryPlayer({
  count: () => slides.value.length,
  durationFor: (i) => themeFor(slides.value[i]).ms,
  onClose: () => emit('close'),
})
const current = computed<Slide | undefined>(() => slides.value[player.index.value])
const theme = computed(() => themeFor(current.value))
const root = ref<HTMLElement | null>(null)
const stage = ref<HTMLElement | null>(null)

// ---- preload artwork of the next slide
watch(
  () => player.index.value,
  (i) => {
    for (const src of slideImages(slides.value[i + 1])) {
      const img = new Image()
      img.src = src
    }
  },
  { immediate: true },
)

// ---- announcements: only for user-initiated changes, never on the auto-advance timer
const announcement = ref('')
function announce() {
  announcement.value = `Slide ${player.index.value + 1} of ${slides.value.length}: ${slideLabel(current.value)}`
}
function go(dir: 'next' | 'prev') {
  const before = player.index.value
  if (dir === 'next') player.next()
  else player.prev()
  if (player.index.value !== before) announce()
}

// ---- fit the slide into the stage (scale down instead of scrolling or clipping)
const fit = ref(1)
let ro: ResizeObserver | null = null
let observed: Element | null = null
function measure() {
  const st = stage.value
  const wrap = st?.querySelector<HTMLElement>('.s-wrap')
  if (!st || !wrap) return
  const cs = getComputedStyle(st)
  const avail = st.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom)
  const natural = wrap.offsetHeight
  fit.value = natural > 0 && avail > 0 ? Math.max(0.45, Math.min(1, avail / natural)) : 1
  if (ro && observed !== wrap) {
    if (observed) ro.unobserve(observed)
    ro.observe(wrap)
    observed = wrap
  }
}
function onSlideEnter() {
  nextTick(measure)
}

// ---- pointer: tap halves, hold to pause, swipe down to close
let down: { x: number; y: number; t: number } | null = null
let last: { x: number; y: number } | null = null
let holdTimer: ReturnType<typeof setTimeout> | undefined

function isControl(target: EventTarget | null): boolean {
  return (
    target instanceof Element && !!target.closest('button, a, select, input, [data-story-control]')
  )
}

function onPointerDown(e: PointerEvent) {
  if (isControl(e.target) || e.button > 0) return
  down = { x: e.clientX, y: e.clientY, t: Date.now() }
  last = { x: e.clientX, y: e.clientY }
  holdTimer = setTimeout(() => player.hold(), 220)
}

function onPointerMove(e: PointerEvent) {
  if (down) last = { x: e.clientX, y: e.clientY }
}

/** Returns true when the movement was a swipe (and handled). */
function handleSwipe(start: { x: number; y: number }, end: { x: number; y: number }): boolean {
  const dy = end.y - start.y
  const dx = end.x - start.x
  if (dy > 90 && Math.abs(dy) > Math.abs(dx)) {
    player.close()
    return true
  }
  if (Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy)) {
    go(dx < 0 ? 'next' : 'prev')
    return true
  }
  return false
}

function onPointerUp(e: PointerEvent) {
  clearTimeout(holdTimer)
  if (!down) return
  const start = down
  down = null
  last = null
  const wasHeld = player.held.value
  player.release()
  if (handleSwipe(start, { x: e.clientX, y: e.clientY })) return
  if (wasHeld) return
  const width = root.value?.clientWidth ?? window.innerWidth
  go(e.clientX < width * 0.35 ? 'prev' : 'next')
}

function onPointerCancel() {
  clearTimeout(holdTimer)
  // the browser took over the gesture: still honour a swipe from the last known position
  if (down && last) handleSwipe(down, last)
  down = null
  last = null
  player.release()
}

// ---- keyboard
const FOCUSABLE = 'button:not([disabled]), a[href], select, input, [tabindex]:not([tabindex="-1"])'

function trapTab(e: KeyboardEvent) {
  const el = root.value
  if (!el) return
  const items = [...el.querySelectorAll<HTMLElement>(FOCUSABLE)].filter(
    (n) => n.offsetParent !== null || n === document.activeElement,
  )
  if (!items.length) return
  const first = items[0]!
  const lastItem = items[items.length - 1]!
  const active = document.activeElement
  if (!el.contains(active) || active === el) {
    e.preventDefault()
    ;(e.shiftKey ? lastItem : first).focus()
  } else if (e.shiftKey && active === first) {
    e.preventDefault()
    lastItem.focus()
  } else if (!e.shiftKey && active === lastItem) {
    e.preventDefault()
    first.focus()
  }
}

function onKey(e: KeyboardEvent) {
  const t = e.target as HTMLElement | null
  const onControl = !!t?.closest?.('button, a, select, input')
  const inField = !!t?.closest?.('select, input, textarea')
  switch (e.key) {
    case 'ArrowRight':
      if (inField) return
      e.preventDefault()
      go('next')
      break
    case 'ArrowLeft':
      if (inField) return
      e.preventDefault()
      go('prev')
      break
    case ' ':
    case 'Spacebar':
      if (onControl) return
      e.preventDefault()
      player.togglePause()
      break
    case 'Escape':
      e.preventDefault()
      player.close()
      break
    case 'Tab':
      trapTab(e)
      break
  }
}

onMounted(() => {
  window.addEventListener('keydown', onKey)
  document.documentElement.style.overflow = 'hidden'
  if (typeof ResizeObserver !== 'undefined') {
    ro = new ResizeObserver(() => measure())
    if (stage.value) ro.observe(stage.value)
  }
  nextTick(() => {
    root.value?.focus()
    measure()
  })
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  document.documentElement.style.overflow = ''
  clearTimeout(holdTimer)
  ro?.disconnect()
})
</script>

<template>
  <div
    ref="root"
    class="story"
    :class="{ 'is-paused': player.paused.value }"
    role="dialog"
    aria-modal="true"
    aria-roledescription="story"
    :aria-label="title"
    tabindex="-1"
    :style="{
      background: theme.bg,
      color: theme.fg,
      '--slide-bg': theme.bg,
      '--slide-fg': theme.fg,
    }"
    data-testid="story"
    :data-kind="current?.kind"
    :data-index="player.index.value"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="onPointerUp"
    @pointercancel="onPointerCancel"
    @contextmenu.prevent
  >
    <Transition name="story-bg">
      <WaveBackground
        :key="player.index.value"
        :palette="theme.waves"
        :seed="player.index.value + 5"
        :coverage="0.42"
      />
    </Transition>

    <header class="story__top" data-testid="story-top">
      <StoryProgress
        :count="slides.length"
        :index="player.index.value"
        :progress="player.progress.value"
      />
      <div class="story__bar">
        <span class="story__title">{{ title }}</span>
        <label v-if="periods.length > 1" class="story__picker" data-story-control>
          <span class="visually-hidden">Choose a period</span>
          <select
            :value="period"
            @change="emit('update:period', ($event.target as HTMLSelectElement).value)"
          >
            <option v-for="p in periods" :key="p.value" :value="p.value">{{ p.label }}</option>
          </select>
        </label>
        <BaseButton
          variant="ghost"
          size="sm"
          icon-only
          class="story__btn"
          :icon="player.paused.value ? 'play' : 'pause'"
          :label="player.paused.value ? 'Resume story' : 'Pause story'"
          data-testid="story-pause"
          @click.stop="player.togglePause()"
        />
        <BaseButton
          variant="ghost"
          size="sm"
          icon-only
          class="story__btn"
          icon="close"
          label="Close story"
          data-testid="story-close"
          @click.stop="player.close()"
        />
      </div>
    </header>

    <section
      ref="stage"
      class="story__stage"
      data-testid="story-stage"
      :style="{ '--fit': fit }"
      :data-fit="fit.toFixed(2)"
    >
      <Transition name="slide" mode="out-in" @enter="onSlideEnter">
        <div
          v-if="current"
          :key="player.index.value"
          class="story__slide"
          role="group"
          aria-roledescription="slide"
          :aria-label="`${player.index.value + 1} of ${slides.length}: ${slideLabel(current)}`"
        >
          <component
            :is="SLIDE_COMPONENTS[current.kind]"
            :slide="current"
            v-bind="current.kind === 'outro' ? { title } : {}"
          />
        </div>
      </Transition>
    </section>

    <footer class="story__foot" data-story-control data-testid="story-foot">
      <p class="story__paused" :class="{ 'is-on': player.paused.value }" role="status">
        <span v-if="player.paused.value">Paused</span>
      </p>
      <div class="story__nav">
        <BaseButton
          variant="ghost"
          icon-only
          icon="chevronLeft"
          class="story__btn"
          label="Previous slide"
          data-testid="story-prev"
          @click.stop="go('prev')"
        />
        <BaseButton
          variant="ghost"
          icon-only
          icon="chevronRight"
          class="story__btn"
          :label="player.isLast.value ? 'Last slide' : 'Next slide'"
          :disabled="player.isLast.value"
          data-testid="story-next"
          @click.stop="go('next')"
        />
      </div>
    </footer>
    <p class="visually-hidden" aria-live="polite" data-testid="story-announce">
      {{ announcement }}
    </p>
  </div>
</template>

<style scoped>
.story {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  grid-template-columns: minmax(0, 1fr);
  overflow: hidden;
  isolation: isolate;
  user-select: none;
  -webkit-user-select: none;
  touch-action: none;
  outline: none;
  transition:
    background-color 500ms var(--ease-out),
    color 500ms;
}
.story__top {
  position: relative;
  z-index: 2;
  display: grid;
  gap: 12px;
  width: 100%;
  max-width: 720px;
  margin: 0 auto;
  padding: calc(14px + env(safe-area-inset-top)) 16px 0;
}
.story__bar {
  display: flex;
  align-items: center;
  gap: 8px;
}
.story__title {
  flex: 1;
  min-width: 0;
  font-weight: 800;
  font-size: 1.0625rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
@media (max-width: 520px) {
  .story__title {
    font-size: 0.9375rem;
  }
  .story__bar {
    flex-wrap: wrap;
  }
  .story__title {
    flex-basis: 100%;
  }
  .story__picker {
    margin-right: auto;
  }
}
.story__picker select {
  min-height: var(--tap);
  padding: 0 14px;
  border: 2px solid color-mix(in srgb, var(--slide-fg) 45%, transparent);
  border-radius: var(--radius-pill);
  background: color-mix(in srgb, var(--slide-bg) 88%, transparent);
  color: var(--slide-fg);
  font-weight: 700;
}
.story__picker option {
  color: #0b130f;
}
/* solid backdrop in the slide colour: readable over any wave */
.story__btn {
  color: var(--slide-fg) !important;
  background: color-mix(in srgb, var(--slide-bg) 88%, transparent) !important;
  border-color: color-mix(in srgb, var(--slide-fg) 45%, transparent) !important;
  backdrop-filter: blur(6px);
}
.story__btn:disabled {
  opacity: 0.45;
}
.story__stage {
  position: relative;
  z-index: 1;
  min-height: 0;
  overflow: hidden;
  padding: 12px 0;
  display: grid;
  align-content: safe center;
  /* swipes must reach our pointer handlers, wherever they start */
  touch-action: none;
}
.story__stage :deep(*) {
  touch-action: none;
}
.story__slide {
  min-width: 0;
}
.story__foot {
  position: relative;
  z-index: 3;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  max-width: 720px;
  margin: 0 auto;
  padding: 8px calc(16px + env(safe-area-inset-right)) calc(14px + env(safe-area-inset-bottom))
    calc(16px + env(safe-area-inset-left));
}
.story__nav {
  display: flex;
  gap: 10px;
  margin-left: auto;
}
.story__paused {
  min-height: 1px;
}
.story__paused.is-on {
  padding: 8px 16px;
  border-radius: var(--radius-pill);
  background: color-mix(in srgb, var(--slide-bg) 88%, transparent);
  border: 2px solid color-mix(in srgb, var(--slide-fg) 45%, transparent);
  color: var(--slide-fg);
  font-weight: 700;
}
@media (max-height: 520px) {
  .story__top {
    gap: 6px;
    padding-top: calc(8px + env(safe-area-inset-top));
  }
  .story__foot {
    padding-top: 4px;
    padding-bottom: calc(8px + env(safe-area-inset-bottom));
  }
}
.slide-enter-active,
.slide-leave-active {
  transition:
    opacity 260ms var(--ease-out),
    transform 260ms var(--ease-out);
}
.slide-enter-from {
  opacity: 0;
  transform: translateX(24px);
}
.slide-leave-to {
  opacity: 0;
  transform: translateX(-24px);
}
.story-bg-enter-active,
.story-bg-leave-active {
  transition: opacity 500ms;
}
.story-bg-enter-from,
.story-bg-leave-to {
  opacity: 0;
}
@media (prefers-reduced-motion: reduce) {
  .slide-enter-active,
  .slide-leave-active,
  .story-bg-enter-active,
  .story-bg-leave-active {
    transition: none;
  }
}
</style>
