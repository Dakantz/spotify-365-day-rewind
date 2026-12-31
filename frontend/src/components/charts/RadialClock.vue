<script setup lang="ts">
/** 24-hour radial bar "clock": one bar per hour, length ∝ minutes. */
import { computed } from 'vue'
import { maxOf } from '@/utils/chart'
import { formatDuration, formatHour } from '@/utils/format'

const props = withDefaults(
  defineProps<{
    values: readonly number[]
    peak?: number | null
    size?: number
    tone?: 'accent' | 'ink'
  }>(),
  {
    peak: null,
    size: 280,
    tone: 'accent',
  },
)

const max = computed(() => maxOf(props.values) || 1)
const bars = computed(() => {
  const c = 100
  const inner = 34
  const outer = 92
  return Array.from({ length: 24 }, (_, h) => {
    const v = props.values[h] ?? 0
    const len = inner + ((outer - inner) * v) / max.value
    const a = ((h / 24) * 360 - 90) * (Math.PI / 180)
    return {
      h,
      v,
      x1: c + inner * Math.cos(a),
      y1: c + inner * Math.sin(a),
      x2: c + Math.max(inner + 2, len) * Math.cos(a),
      y2: c + Math.max(inner + 2, len) * Math.sin(a),
    }
  })
})
const summary = computed(() =>
  props.peak != null
    ? `Listening by hour of day, peak at ${formatHour(props.peak)}`
    : 'Listening by hour of day',
)
</script>

<template>
  <svg
    :width="size"
    :height="size"
    viewBox="0 0 200 200"
    class="clock"
    :class="`clock--${tone}`"
    role="img"
    :aria-label="summary"
  >
    <circle cx="100" cy="100" r="30" class="clock__face" />
    <line
      v-for="b in bars"
      :key="b.h"
      :x1="b.x1"
      :y1="b.y1"
      :x2="b.x2"
      :y2="b.y2"
      class="clock__bar"
      :class="{ 'is-peak': b.h === peak }"
    >
      <title>{{ formatHour(b.h) }} · {{ formatDuration(b.v) }}</title>
    </line>
    <text
      v-for="h in [0, 6, 12, 18]"
      :key="h"
      :x="100 + 22 * Math.cos(((h / 24) * 360 - 90) * (Math.PI / 180))"
      :y="100 + 22 * Math.sin(((h / 24) * 360 - 90) * (Math.PI / 180))"
      dy="0.35em"
      text-anchor="middle"
      class="clock__label"
    >
      {{ h }}
    </text>
  </svg>
</template>

<style scoped>
.clock {
  max-width: 100%;
  height: auto;
}
.clock__face {
  fill: none;
  stroke: currentColor;
  opacity: 0.2;
}
.clock__bar {
  stroke: var(--seq-3);
  stroke-width: 5.2;
  stroke-linecap: round;
}
.clock__bar.is-peak {
  stroke: var(--yellow);
}
.clock--ink .clock__bar {
  stroke: currentColor;
  opacity: 0.55;
}
.clock--ink .clock__bar.is-peak {
  opacity: 1;
}
.clock__label {
  font-size: 11px;
  font-weight: 700;
  fill: currentColor;
  opacity: 0.7;
}
</style>
