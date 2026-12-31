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
    <div
      class="heat__scroll"
      tabindex="0"
      role="region"
      aria-label="Minutes by weekday and hour, scrollable"
    >
      <table class="heat__grid">
        <caption class="visually-hidden">
          Minutes listened by weekday (rows) and hour of day (columns)
        </caption>
        <thead>
          <tr class="heat__row heat__row--head">
            <td class="heat__corner" />
            <th v-for="h in 24" :key="h" scope="col" class="heat__hour">
              <span :class="{ 'visually-hidden': (h - 1) % 6 !== 0 }">{{ formatHour(h - 1) }}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, d) in rows" :key="d" class="heat__row">
            <th scope="row" class="heat__day">
              <span aria-hidden="true">{{ WEEKDAYS_SHORT[d] }}</span><span
                class="visually-hidden"
                >{{ WEEKDAYS[d] }}</span
              >
            </th>
            <td
              v-for="(v, h) in row"
              :key="h"
              class="heat__cell"
              :class="[`lvl-${intensityLevel(v, max)}`, { 'is-active': active === `${d}-${h}` }]"
              :title="`${WEEKDAYS[d]} ${formatHour(h)} · ${formatDuration(v)}`"
              @pointerenter="active = `${d}-${h}`"
              @pointerleave="active = null"
            >
              <span class="heat__sq" aria-hidden="true" /><span class="visually-hidden">{{
                formatDuration(v)
              }}</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <figcaption class="heat__legend" aria-hidden="true">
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
  width: 100%;
  min-width: 560px;
  border-collapse: separate;
  border-spacing: 3px;
  table-layout: fixed;
}
.heat__corner,
.heat__day {
  width: 44px;
}
.heat__day,
.heat__hour {
  padding: 0;
  font-weight: 400;
  text-align: left;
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
.heat__sq {
  display: block;
  aspect-ratio: 1;
}
.heat__cell {
  padding: 0;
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
  display: inline-block;
  width: 16px;
  height: 16px;
}
</style>
