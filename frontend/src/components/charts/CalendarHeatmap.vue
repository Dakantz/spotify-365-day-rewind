<script setup lang="ts">
/** GitHub-style year calendar of daily minutes; scrolls horizontally on narrow screens. */
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import type { CalendarDay } from '@/api/types'
import { intensityLevel } from '@/utils/chart'
import { formatDate, formatDuration, shortMonth, toIsoDate, WEEKDAYS_SHORT } from '@/utils/format'
import { addDays } from '@/utils/period'

const props = defineProps<{ year: number; days: CalendarDay[]; maxMinutes: number }>()

interface Cell {
  date: string
  minutes: number
  inYear: boolean
  future: boolean
}

const byDate = computed(() => new Map(props.days.map((d) => [d.date, d])))

const weeks = computed<Cell[][]>(() => {
  const jan1 = new Date(props.year, 0, 1)
  const start = addDays(jan1, -((jan1.getDay() + 6) % 7))
  const end = new Date(props.year, 11, 31)
  const today = new Date()
  const out: Cell[][] = []
  for (let d = start; d <= end; d = addDays(d, 7)) {
    const week: Cell[] = []
    for (let i = 0; i < 7; i++) {
      const day = addDays(d, i)
      const iso = toIsoDate(day)
      week.push({
        date: iso,
        minutes: byDate.value.get(iso)?.minutes ?? 0,
        inYear: day.getFullYear() === props.year,
        future: day > today,
      })
    }
    out.push(week)
  }
  return out
})

const months = computed(() =>
  weeks.value.map((w) => {
    const first = w.find((c) => c.inYear && c.date.endsWith('-01'))
    return first ? shortMonth(Number(first.date.slice(5, 7)) - 1) : ''
  }),
)

/** Row labels: Mon, Wed, Fri, Sun on their own rows; the others stay blank. */
const dayLabels = WEEKDAYS_SHORT.map((d, i) => (i % 2 === 0 ? d : ''))

// Open on today when showing the current year (on narrow screens December is far right).
const scroller = ref<HTMLElement | null>(null)
function scrollToToday() {
  const el = scroller.value
  if (!el || props.year !== new Date().getFullYear()) return
  const todayCell = el.querySelector<HTMLElement>('[data-today]')
  if (!todayCell) return
  const target = todayCell.offsetLeft - el.clientWidth + 48
  el.scrollLeft = Math.max(0, target)
}
onMounted(() => nextTick(scrollToToday))
watch(
  () => props.year,
  () => nextTick(scrollToToday),
)
const todayIso = toIsoDate(new Date())
</script>

<template>
  <figure class="cal">
    <div
      ref="scroller"
      class="cal__scroll"
      tabindex="0"
      role="region"
      :aria-label="`Listening calendar ${year}, scrollable`"
    >
      <div class="cal__inner">
        <div class="cal__days" aria-hidden="true" data-testid="cal-days">
          <!-- spacer for the month row, then one label per weekday row -->
          <span class="cal__spacer" />
          <span v-for="(d, i) in dayLabels" :key="i" :data-row="i">{{ d }}</span>
        </div>
        <div class="cal__weeks">
          <div class="cal__months" aria-hidden="true">
            <span v-for="(m, i) in months" :key="i">{{ m }}</span>
          </div>
          <div class="cal__grid" role="list">
            <div v-for="(w, wi) in weeks" :key="wi" class="cal__week">
              <span
                v-for="c in w"
                :key="c.date"
                class="cal__cell"
                :class="[
                  c.inYear && !c.future ? `lvl-${intensityLevel(c.minutes, maxMinutes)}` : 'is-out',
                ]"
                :role="c.inYear ? 'listitem' : undefined"
                :data-today="c.date === todayIso ? '' : undefined"
                :aria-label="
                  c.inYear ? `${formatDate(c.date)}: ${formatDuration(c.minutes)}` : undefined
                "
                :title="
                  c.inYear ? `${formatDate(c.date)} · ${formatDuration(c.minutes)}` : undefined
                "
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  </figure>
</template>

<style scoped>
.cal {
  --cell: 14px;
  --gap: 3px;
}
.cal__scroll {
  position: relative;
  overflow-x: auto;
  padding-bottom: 8px;
}
.cal__inner {
  display: flex;
  gap: 8px;
  width: max-content;
}
.cal__days {
  display: grid;
  /* the month row has no gap below it in the grid column, so subtract one here */
  grid-template-rows: calc(20px - var(--gap)) repeat(7, var(--cell));
  row-gap: var(--gap);
  font-size: 0.8125rem;
  line-height: var(--cell);
  color: var(--text-3);
}
.cal__days span {
  height: var(--cell);
}
.cal__days .cal__spacer {
  height: calc(20px - var(--gap));
}
.cal__months,
.cal__grid {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: var(--cell);
  gap: var(--gap);
}
.cal__months {
  height: 20px;
  font-size: 0.8125rem;
  color: var(--text-3);
  white-space: nowrap;
}
.cal__week {
  display: grid;
  grid-template-rows: repeat(7, var(--cell));
  gap: var(--gap);
}
.cal__cell {
  width: var(--cell);
  height: var(--cell);
  border-radius: 3px;
  background: var(--seq-0);
}
.cal__cell.lvl-0 {
  /* visible empty days in both themes */
  box-shadow: inset 0 0 0 1px var(--line-strong);
}
.cal__cell.is-out {
  background: transparent;
  box-shadow: none;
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
@media (min-width: 1100px) {
  .cal {
    --cell: 17px;
    --gap: 4px;
  }
}
</style>
