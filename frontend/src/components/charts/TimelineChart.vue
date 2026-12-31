<script setup lang="ts">
/** Area chart of minutes over time with crosshair tooltip and keyboard navigation. */
import { computed, ref } from 'vue'
import type { Scale, TimelinePoint } from '@/api/types'
import { useElementSize } from '@/composables/useElementSize'
import { linePath, maxOf, niceMax } from '@/utils/chart'
import { formatDuration, formatMonth, formatNumber, formatShortDate } from '@/utils/format'
import ChartTooltip from './ChartTooltip.vue'

const props = withDefaults(
  defineProps<{ points: TimelinePoint[]; scale?: Scale; height?: number; label?: string }>(),
  { scale: 'day', height: 240, label: 'Minutes listened over time' },
)

const root = ref<HTMLElement | null>(null)
const { width } = useElementSize(root)
const pad = { top: 16, right: 12, bottom: 32, left: 44 }
const active = ref<number | null>(null)

const max = computed(() => niceMax(maxOf(props.points.map((p) => p.minutes))))
const innerW = computed(() => Math.max(10, width.value - pad.left - pad.right))
const innerH = computed(() => props.height - pad.top - pad.bottom)

const xy = computed<[number, number][]>(() => {
  const n = props.points.length
  return props.points.map((p, i) => [
    pad.left + (n <= 1 ? innerW.value / 2 : (i / (n - 1)) * innerW.value),
    pad.top + innerH.value - (p.minutes / max.value) * innerH.value,
  ])
})
const line = computed(() => linePath(xy.value))
const area = computed(() => {
  const pts = xy.value
  if (!pts.length) return ''
  const baseY = pad.top + innerH.value
  return `${linePath(pts)} L${pts[pts.length - 1]![0].toFixed(1)} ${baseY} L${pts[0]![0].toFixed(1)} ${baseY} Z`
})
const ticks = computed(() =>
  [0, 0.5, 1].map((f) => ({ y: pad.top + innerH.value * (1 - f), v: max.value * f })),
)

const fmtX = (iso: string) => (props.scale === 'month' ? formatMonth(iso) : formatShortDate(iso))
const xLabels = computed(() => {
  const n = props.points.length
  if (!n) return []
  const idx = n < 3 ? [0, n - 1] : [0, Math.floor((n - 1) / 2), n - 1]
  return [...new Set(idx)].map((i) => ({
    x: xy.value[i]![0],
    text: fmtX(props.points[i]!.start),
    i,
    n,
  }))
})

function onMove(e: PointerEvent) {
  const n = props.points.length
  if (!n || !root.value) return
  const x = e.clientX - root.value.getBoundingClientRect().left - pad.left
  active.value = Math.min(n - 1, Math.max(0, Math.round((x / innerW.value) * (n - 1))))
}
function onKey(e: KeyboardEvent) {
  const n = props.points.length
  if (!n) return
  if (e.key === 'ArrowRight') active.value = Math.min(n - 1, (active.value ?? -1) + 1)
  else if (e.key === 'ArrowLeft') active.value = Math.max(0, (active.value ?? n) - 1)
  else return
  e.preventDefault()
}
const activePoint = computed(() => (active.value != null ? props.points[active.value] : null))
const activeXY = computed(() => (active.value != null ? xy.value[active.value] : null))
</script>

<template>
  <figure ref="root" class="timeline" :style="{ height: `${height}px` }">
    <svg
      :width="width"
      :height="height"
      role="img"
      :aria-label="label"
      tabindex="0"
      @pointermove="onMove"
      @pointerleave="active = null"
      @keydown="onKey"
      @blur="active = null"
    >
      <g class="timeline__grid">
        <g v-for="t in ticks" :key="t.y">
          <line :x1="pad.left" :x2="width - pad.right" :y1="t.y" :y2="t.y" />
          <text :x="pad.left - 8" :y="t.y" dy="0.35em" text-anchor="end">
            {{ formatNumber(t.v) }}
          </text>
        </g>
      </g>
      <path v-if="area" :d="area" class="timeline__area" />
      <path v-if="line" :d="line" class="timeline__line" />
      <text
        v-for="l in xLabels"
        :key="l.i"
        :x="l.x"
        :y="height - 8"
        :text-anchor="l.i === 0 ? 'start' : l.i === l.n - 1 ? 'end' : 'middle'"
        class="timeline__x"
      >
        {{ l.text }}
      </text>
      <g v-if="activeXY">
        <line
          :x1="activeXY[0]"
          :x2="activeXY[0]"
          :y1="pad.top"
          :y2="pad.top + innerH"
          class="timeline__cross"
        />
        <circle :cx="activeXY[0]" :cy="activeXY[1]" r="6" class="timeline__dot" />
      </g>
    </svg>
    <ChartTooltip v-if="activePoint && activeXY" :x="activeXY[0]" :y="activeXY[1]" :visible="true">
      {{ fmtX(activePoint.start) }} · {{ formatDuration(activePoint.minutes) }}
    </ChartTooltip>
    <table class="visually-hidden">
      <caption>
        {{
          label
        }}
      </caption>
      <thead>
        <tr>
          <th scope="col">Period starting</th>
          <th scope="col">Minutes</th>
          <th scope="col">Plays</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="p in points" :key="p.start">
          <td>{{ fmtX(p.start) }}</td>
          <td>{{ Math.round(p.minutes) }}</td>
          <td>{{ p.plays }}</td>
        </tr>
      </tbody>
    </table>
  </figure>
</template>

<style scoped>
.timeline {
  position: relative;
  width: 100%;
}
svg {
  display: block;
  overflow: visible;
  touch-action: pan-y;
}
svg:focus-visible {
  outline: 3px solid var(--focus);
  outline-offset: 4px;
  border-radius: 12px;
}
.timeline__grid line {
  stroke: var(--line);
  stroke-width: 1;
}
.timeline__grid text,
.timeline__x {
  fill: var(--text-3);
  font-size: 13px;
}
.timeline__area {
  fill: var(--accent);
  opacity: 0.18;
}
.timeline__line {
  fill: none;
  stroke: var(--accent);
  stroke-width: 2.5;
  stroke-linejoin: round;
}
.timeline__cross {
  stroke: var(--text-2);
  stroke-dasharray: 3 4;
}
.timeline__dot {
  fill: var(--accent);
  stroke: var(--bg);
  stroke-width: 3;
}
</style>
