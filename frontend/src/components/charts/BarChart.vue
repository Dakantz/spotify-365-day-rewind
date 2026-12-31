<script setup lang="ts">
/** Vertical bars (e.g. minutes by hour or weekday) built from HTML for crisp text. */
import { computed, ref, useId } from 'vue'
import { maxOf } from '@/utils/chart'
import { formatDuration } from '@/utils/format'

const props = withDefaults(
  defineProps<{
    values: readonly number[]
    labels: readonly string[]
    /** show every n-th label */
    labelEvery?: number
    highlight?: number | null
    height?: number
    label: string
    format?: (v: number) => string
    /** label the highlighted bar with its value */
    showPeak?: boolean
    /** bars to emphasise (e.g. the selected period); the others are dimmed */
    marked?: readonly boolean[] | null
  }>(),
  {
    labelEvery: 1,
    highlight: null,
    height: 180,
    format: formatDuration,
    showPeak: true,
    marked: null,
  },
)

const max = computed(() => maxOf(props.values) || 1)
const active = ref<number | null>(null)
const uid = useId()
const plot = ref<HTMLElement | null>(null)

/** One tab stop for the whole chart; arrow keys move between bars. */
function onKey(e: KeyboardEvent) {
  const n = props.values.length
  if (!n) return
  const cur = active.value ?? props.highlight ?? -1
  let next: number | null = null
  if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = Math.min(n - 1, cur + 1)
  else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = Math.max(0, cur < 0 ? 0 : cur - 1)
  else if (e.key === 'Home') next = 0
  else if (e.key === 'End') next = n - 1
  if (next == null) return
  e.preventDefault()
  active.value = next
}

/** Touch/mouse: pick the bar under the pointer (bars can be 11 px wide on phones). */
function onPointer(e: PointerEvent) {
  const el = plot.value
  if (!el || !props.values.length) return
  const rect = el.getBoundingClientRect()
  const x = Math.min(Math.max(0, e.clientX - rect.left), rect.width - 1)
  active.value = Math.floor((x / rect.width) * props.values.length)
}
</script>

<template>
  <figure class="bars" role="group" :aria-label="label">
    <div
      ref="plot"
      class="bars__plot"
      :style="{ height: `${height}px` }"
      tabindex="0"
      role="group"
      :aria-label="`${label}. Use the arrow keys to read each bar.`"
      :aria-activedescendant="active != null ? `${uid}-${active}` : undefined"
      @keydown="onKey"
      @focus="active = active ?? highlight ?? 0"
      @blur="active = null"
      @pointermove="onPointer"
      @pointerdown="onPointer"
      @pointerleave="active = null"
    >
      <div
        v-for="(v, i) in values"
        :id="`${uid}-${i}`"
        :key="i"
        class="bars__col"
        role="img"
        :aria-label="`${labels[i]}: ${format(v)}`"
      >
        <span
          class="bars__bar"
          :class="{
            'is-hi': i === highlight || (marked != null && marked[i]),
            'is-dim': marked != null && !marked[i],
            'is-active': i === active,
          }"
          :style="{ height: `${Math.max(v > 0 ? 3 : 0, (v / max) * 100)}%` }"
          ><span
            v-if="i === highlight && active == null && showPeak && v > 0"
            class="bars__peak"
            aria-hidden="true"
            >{{ format(v) }}</span
          ></span
        >
        <span v-if="active === i" class="bars__tip" aria-hidden="true"
          >{{ labels[i] }} · {{ format(v) }}</span
        >
      </div>
    </div>
    <div class="bars__labels" aria-hidden="true">
      <span v-for="(l, i) in labels" :key="i">{{ i % labelEvery === 0 ? l : '' }}</span>
    </div>
  </figure>
</template>

<style scoped>
.bars__plot {
  position: relative;
  margin-top: 24px;
  touch-action: pan-y;
  display: flex;
  align-items: flex-end;
  gap: 2px;
  border-bottom: 1px solid var(--line-strong);
}
.bars__col {
  position: relative;
  flex: 1;
  height: 100%;
  display: flex;
  align-items: flex-end;
  min-width: 0;
  outline-offset: 2px;
}
.bars__bar {
  position: relative;
  width: 100%;
  background: var(--seq-3);
  border-radius: 4px 4px 0 0;
  transition: background-color var(--dur);
}
.bars__bar.is-hi {
  background: var(--accent);
}
.bars__bar.is-dim {
  background: var(--seq-2);
}
.bars__bar.is-active {
  background: var(--yellow);
}
.bars__tip {
  position: absolute;
  bottom: calc(100% + 6px);
  left: 50%;
  transform: translateX(-50%);
  z-index: 3;
  padding: 6px 10px;
  border-radius: 10px;
  background: var(--text);
  color: var(--bg);
  font-size: 0.8125rem;
  font-weight: 600;
  white-space: nowrap;
  pointer-events: none;
}
.bars__peak {
  position: absolute;
  bottom: calc(100% + 4px);
  left: 50%;
  transform: translateX(-50%);
  font-size: 0.8125rem;
  font-weight: 700;
  white-space: nowrap;
  color: var(--text-2);
  pointer-events: none;
}
.bars__labels {
  display: flex;
  gap: 2px;
  margin-top: 8px;
}
.bars__labels span {
  flex: 1;
  min-width: 0;
  font-size: 0.8125rem;
  color: var(--text-3);
  text-align: center;
  overflow: visible;
  white-space: nowrap;
}
</style>
