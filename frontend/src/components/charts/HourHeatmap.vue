<script setup lang="ts">
/** Weekday × hour heatmap of minutes (one sequential hue). */
import { computed, ref } from 'vue'
import { intensityLevel, maxOf } from '@/utils/chart'
import { formatDuration, formatHour, WEEKDAYS, WEEKDAYS_SHORT } from '@/utils/format'

const props = defineProps<{ data: readonly (readonly number[])[] }>()
const max = computed(() => maxOf(props.data.flat()))
const active = ref<string | null>(null)
const rows = computed(() =>
  Array.from({ length: 7 }, (_, d) =>
    Array.from({ length: 24 }, (_, h) => props.data[d]?.[h] ?? 0),
  ),
)
</script>

<template>
  <figure class="heat">
    <div class="heat__scroll">
      <div class="heat__grid" role="grid" aria-label="Minutes by weekday and hour">
        <div class="heat__row heat__row--head" role="row">
          <span role="columnheader" class="heat__corner" />
          <span v-for="h in 24" :key="h" role="columnheader" class="heat__hour">{{
            (h - 1) % 6 === 0 ? formatHour(h - 1) : ''
          }}</span>
        </div>
        <div v-for="(row, d) in rows" :key="d" class="heat__row" role="row">
          <span role="rowheader" class="heat__day">{{ WEEKDAYS_SHORT[d] }}</span>
          <span
            v-for="(v, h) in row"
            :key="h"
            role="gridcell"
            tabindex="-1"
            class="heat__cell"
            :class="[`lvl-${intensityLevel(v, max)}`, { 'is-active': active === `${d}-${h}` }]"
            :aria-label="`${WEEKDAYS[d]} ${formatHour(h)}: ${formatDuration(v)}`"
            :title="`${WEEKDAYS[d]} ${formatHour(h)} · ${formatDuration(v)}`"
            @pointerenter="active = `${d}-${h}`"
            @pointerleave="active = null"
          />
        </div>
      </div>
    </div>
    <figcaption class="heat__legend">
      <span>Less</span>
      <span v-for="l in 5" :key="l" class="heat__cell heat__cell--legend" :class="`lvl-${l - 1}`" />
      <span>More</span>
    </figcaption>
  </figure>
</template>

<style scoped>
.heat__scroll {
  position: relative;
  overflow-x: auto;
  padding-bottom: 4px;
}
.heat__grid {
  display: grid;
  gap: 3px;
  min-width: 560px;
}
.heat__row {
  display: grid;
  grid-template-columns: 44px repeat(24, 1fr);
  gap: 3px;
  align-items: center;
}
.heat__day,
.heat__hour {
  font-size: 0.8125rem;
  color: var(--text-3);
  white-space: nowrap;
}
.heat__hour {
  overflow: visible;
}
.heat__cell {
  aspect-ratio: 1;
  border-radius: 5px;
  background: var(--seq-0);
}
.heat__cell.is-active {
  outline: 2px solid var(--text);
  outline-offset: 1px;
}
.lvl-1 {
  background: var(--seq-1);
}
.lvl-2 {
  background: var(--seq-2);
}
.lvl-3 {
  background: var(--seq-3);
}
.lvl-4 {
  background: var(--seq-4);
}
.heat__legend {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 4px;
  margin-top: 12px;
  font-size: 0.8125rem;
  color: var(--text-3);
}
.heat__cell--legend {
  width: 16px;
}
</style>
