<script setup lang="ts">
/**
 * Full-screen story player for a Rewind. Tap right/left to navigate, hold or press
 * space to pause, arrows for keyboard navigation, Esc or swipe down to close.
 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { Rewind, Slide } from '@/api/types'
import BaseButton from '@/components/ui/BaseButton.vue'
import WaveBackground from '@/components/ui/WaveBackground.vue'
import { useStoryPlayer } from '@/composables/useStoryPlayer'
import StoryProgress from './StoryProgress.vue'
import { slideImages, themeFor } from './slideTheme'
import { SLIDE_COMPONENTS } from './slides'
import './story.css'

const props = withDefaults(
  defineProps<{
    rewind: Rewind
    periods?: { value: string; label: string }[]
    period?: string
  }>(),
  { periods: () => [], period: '' },
)
const emit = defineEmits<{ close: []; 'update:period': [value: string] }>()

const slides = computed(() => props.rewind.slides)
const player = useStoryPlayer({
  count: () => slides.value.length,
  durationFor: (i) => themeFor(slides.value[i]).ms,
  onClose: () => emit('close'),
})
const current = computed<Slide | undefined>(() => slides.value[player.index.value])
const theme = computed(() => themeFor(current.value))
const root = ref<HTMLElement | null>(null)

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

// ---- pointer: tap halves, hold to pause, swipe down to close
let down: { x: number; y: number; t: number } | null = null
let holdTimer: ReturnType<typeof setTimeout> | undefined

function isControl(target: EventTarget | null): boolean {
  return (
    target instanceof Element && !!target.closest('button, a, select, input, [data-story-control]')
  )
}

function onPointerDown(e: PointerEvent) {
  if (isControl(e.target) || e.button > 0) return
  down = { x: e.clientX, y: e.clientY, t: Date.now() }
  holdTimer = setTimeout(() => player.hold(), 220)
}

function onPointerUp(e: PointerEvent) {
  clearTimeout(holdTimer)
  if (!down) return
  const start = down
  down = null
  const wasHeld = player.held.value
  player.release()
  const dy = e.clientY - start.y
  const dx = e.clientX - start.x
  if (dy > 90 && Math.abs(dy) > Math.abs(dx)) {
    player.close()
    return
  }
  if (Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy)) {
    if (dx < 0) player.next()
    else player.prev()
    return
  }
  if (wasHeld) return
  const width = root.value?.clientWidth ?? window.innerWidth
  if (e.clientX < width * 0.35) player.prev()
  else player.next()
}

function onPointerCancel() {
  clearTimeout(holdTimer)
  down = null
  player.release()
}

// ---- keyboard
function onKey(e: KeyboardEvent) {
  const t = e.target as HTMLElement | null
  const onControl = !!t?.closest?.('button, a, select, input')
  switch (e.key) {
    case 'ArrowRight':
      e.preventDefault()
      player.next()
      break
    case 'ArrowLeft':
      e.preventDefault()
      player.prev()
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
  }
}

onMounted(() => {
  window.addEventListener('keydown', onKey)
  document.documentElement.style.overflow = 'hidden'
  nextTick(() => root.value?.focus())
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  document.documentElement.style.overflow = ''
  clearTimeout(holdTimer)
})

const announce = computed(() => `Slide ${player.index.value + 1} of ${slides.value.length}`)
</script>

<template>
  <div
    ref="root"
    class="story"
    :class="{ 'is-paused': player.paused.value }"
    role="dialog"
    aria-modal="true"
    aria-roledescription="story"
    :aria-label="rewind.title"
    tabindex="-1"
    :style="{ background: theme.bg, color: theme.fg }"
    data-testid="story"
    :data-kind="current?.kind"
    :data-index="player.index.value"
    @pointerdown="onPointerDown"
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

    <header class="story__top">
      <StoryProgress
        :count="slides.length"
        :index="player.index.value"
        :progress="player.progress.value"
      />
      <div class="story__bar">
        <span class="story__title">{{ rewind.title }}</span>
        <label v-if="periods.length > 1" class="story__picker" data-story-control>
          <span class="visually-hidden">Choose a period</span>
          <select
            :value="period"
            :style="{ color: theme.fg }"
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

    <section class="story__stage" aria-live="polite">
      <span class="visually-hidden">{{ announce }}</span>
      <Transition name="slide" mode="out-in">
        <component
          :is="SLIDE_COMPONENTS[current.kind]"
          v-if="current"
          :key="player.index.value"
          :slide="current"
          v-bind="current.kind === 'outro' ? { title: rewind.title } : {}"
        />
      </Transition>
    </section>

    <div class="story__nav" data-story-control>
      <BaseButton
        variant="ghost"
        icon-only
        icon="chevronLeft"
        class="story__btn"
        label="Previous slide"
        data-testid="story-prev"
        @click.stop="player.prev()"
      />
      <BaseButton
        variant="ghost"
        icon-only
        icon="chevronRight"
        class="story__btn"
        label="Next slide"
        data-testid="story-next"
        @click.stop="player.next()"
      />
    </div>
    <p v-if="player.paused.value" class="story__paused" role="status">Paused</p>
  </div>
</template>

<style scoped>
.story {
  position: fixed;
  inset: 0;
  z-index: 100;
  display: grid;
  grid-template-rows: auto 1fr;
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
  border: 2px solid color-mix(in srgb, currentColor 40%, transparent);
  border-radius: var(--radius-pill);
  background: transparent;
  font-weight: 700;
}
.story__picker option {
  color: #0b130f;
}
.story__btn {
  color: inherit !important;
  border-color: color-mix(in srgb, currentColor 40%, transparent) !important;
}
.story__stage {
  position: relative;
  z-index: 1;
  overflow-y: auto;
  padding: 16px 0 110px;
  display: grid;
}
.story__nav {
  position: absolute;
  z-index: 3;
  right: 16px;
  bottom: calc(20px + env(safe-area-inset-bottom));
  display: flex;
  gap: 10px;
}
.story__paused {
  position: absolute;
  z-index: 3;
  left: 16px;
  bottom: calc(28px + env(safe-area-inset-bottom));
  padding: 8px 16px;
  border-radius: var(--radius-pill);
  background: rgba(0, 0, 0, 0.22);
  font-weight: 700;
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
