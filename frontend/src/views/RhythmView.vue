<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import BarChart from '@/components/charts/BarChart.vue'
import CalendarHeatmap from '@/components/charts/CalendarHeatmap.vue'
import HourHeatmap from '@/components/charts/HourHeatmap.vue'
import RadialClock from '@/components/charts/RadialClock.vue'
import PageHero from '@/components/layout/PageHero.vue'
import ListSkeleton from '@/components/stats/ListSkeleton.vue'
import PeriodSwitcher from '@/components/stats/PeriodSwitcher.vue'
import PersonaBadge from '@/components/stats/PersonaBadge.vue'
import StatFigure from '@/components/stats/StatFigure.vue'
import QueryState from '@/components/ui/QueryState.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import { usePeriod } from '@/composables/usePeriod'
import { useCalendar, useRhythm, useStreaks } from '@/composables/useStats'
import {
  formatDays,
  formatDuration,
  formatHour,
  formatShortDate,
  WEEKDAYS,
  WEEKDAYS_SHORT,
} from '@/utils/format'

const { params, tz, label, description } = usePeriod()
const rhythm = useRhythm(params)
const streaks = useStreaks(tz)
const years = useQuery({
  queryKey: ['rewind-years'],
  queryFn: () => api.rewindYears(),
  staleTime: 10 * 60_000,
})
const year = ref(new Date().getFullYear())
const calendar = useCalendar(year, tz)
const yearOptions = computed(() =>
  (years.data.value?.years ?? [year.value])
    .slice(0, 5)
    .map((y) => ({ value: y, label: String(y) })),
)
const hours = Array.from({ length: 24 }, (_, h) => formatHour(h))
const isEmpty = computed(
  () => rhythm.data.value != null && rhythm.data.value.by_hour.every((v) => v === 0),
)
const rangeLabel = (r: { start: string; end: string } | null | undefined) =>
  r
    ? `${formatShortDate(r.start, { year: true })} – ${formatShortDate(r.end, { year: true })}`
    : 'No streak right now'
</script>

<template>
  <div>
    <PageHero
      title="Your rhythm"
      lead="When you listen, how often, and how long you keep it going."
      :seed="7"
    >
      <PeriodSwitcher />
    </PageHero>

    <div class="container">
      <section aria-labelledby="streaks-title">
        <div class="section-head rhythm__scope">
          <h2 id="streaks-title" class="rhythm__h2">Streaks</h2>
          <span class="scope-tag" data-testid="streaks-scope"
            >All time · not affected by the period</span
          >
        </div>
        <QueryState
          :loading="streaks.isPending.value"
          :error="streaks.error.value"
          @retry="streaks.refetch()"
        >
          <template #loading><ListSkeleton variant="figures" :rows="2" /></template>
          <dl class="streaks" data-testid="streaks">
            <StatFigure
              label="Current streak"
              :value="streaks.data.value?.current?.length ?? 0"
              :format="formatDays"
              tone="coral"
              :note="rangeLabel(streaks.data.value?.current)"
            />
            <StatFigure
              label="Longest streak"
              :value="streaks.data.value?.longest?.length ?? 0"
              :format="formatDays"
              tone="yellow"
              :note="rangeLabel(streaks.data.value?.longest)"
            />
          </dl>
        </QueryState>
      </section>

      <QueryState
        :loading="rhythm.isPending.value"
        :error="rhythm.error.value"
        :empty="isEmpty"
        empty-title="No rhythm yet"
        @retry="rhythm.refetch()"
      >
        <template #loading><ListSkeleton variant="chart" /></template>
        <template v-if="rhythm.data.value">
          <div class="section-head rhythm__scope section">
            <h2 class="rhythm__h2">Daily rhythm</h2>
            <span class="scope-tag scope-tag--period" data-testid="rhythm-scope"
              >{{ label }} · {{ description }}</span
            >
          </div>
          <div class="rhythm__top">
            <section class="card clock" aria-labelledby="clock-title">
              <h2 id="clock-title">Around the clock</h2>
              <RadialClock
                :values="rhythm.data.value.by_hour"
                :peak="rhythm.data.value.peak_hour"
                :size="340"
              />
              <p v-if="rhythm.data.value.peak_hour != null" class="muted">
                Your peak hour is <strong>{{ formatHour(rhythm.data.value.peak_hour) }}</strong>
                <template v-if="rhythm.data.value.peak_weekday != null"
                  >, busiest day {{ WEEKDAYS[rhythm.data.value.peak_weekday] }}</template
                >.
              </p>
            </section>
            <div class="rhythm__side">
              <PersonaBadge :persona="rhythm.data.value.persona" />
              <section class="card" aria-labelledby="weekday-title">
                <h2 id="weekday-title" class="rhythm__h">By weekday</h2>
                <BarChart
                  :values="rhythm.data.value.by_weekday"
                  :labels="WEEKDAYS_SHORT"
                  :highlight="rhythm.data.value.peak_weekday"
                  label="Minutes by weekday"
                  :height="150"
                />
              </section>
            </div>
          </div>

          <section class="section card" aria-labelledby="heat-title">
            <div class="section-head">
              <h2 id="heat-title">Weekday × hour</h2>
              <span class="muted">Times in {{ rhythm.data.value.tz }}</span>
            </div>
            <HourHeatmap :data="rhythm.data.value.heatmap" />
          </section>

          <section class="section card" aria-labelledby="hour-title">
            <h2 id="hour-title" class="rhythm__h">By hour</h2>
            <BarChart
              :values="rhythm.data.value.by_hour"
              :labels="hours"
              :label-every="6"
              :highlight="rhythm.data.value.peak_hour"
              label="Minutes by hour of day"
            />
          </section>
        </template>
      </QueryState>

      <section class="section card" aria-labelledby="cal-title">
        <div class="section-head">
          <div>
            <h2 id="cal-title">Listening calendar</h2>
            <span class="scope-tag">Calendar year · pick it on the right</span>
            <p v-if="calendar.data.value" class="muted">
              {{ formatDuration(calendar.data.value.total_minutes) }} in {{ year }} ·
              {{ calendar.data.value.days.length }} active days
            </p>
          </div>
          <SegmentedControl v-model="year" :options="yearOptions" label="Calendar year" size="md" />
        </div>
        <QueryState
          :loading="calendar.isPending.value"
          :error="calendar.error.value"
          @retry="calendar.refetch()"
        >
          <template #loading><ListSkeleton variant="chart" /></template>
          <CalendarHeatmap
            v-if="calendar.data.value"
            :year="year"
            :days="calendar.data.value.days"
            :max-minutes="calendar.data.value.max_minutes"
          />
        </QueryState>
      </section>
    </div>
  </div>
</template>

<style scoped>
.rhythm__scope {
  margin-bottom: 20px;
}
.rhythm__h2 {
  font-size: var(--fs-h2);
}
.scope-tag {
  display: inline-flex;
  align-items: center;
  min-height: 36px;
  padding: 4px 14px;
  border-radius: var(--radius-pill);
  background: var(--surface-2);
  color: var(--text-2);
  font-weight: 700;
  font-size: 0.9375rem;
}
.scope-tag--period {
  background: var(--accent);
  color: var(--on-accent);
}
.streaks {
  display: grid;
  gap: var(--gap);
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  margin: 0;
}
.rhythm__top {
  display: grid;
  gap: var(--gap);
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr);
}
.clock {
  display: grid;
  justify-items: center;
  gap: 16px;
  text-align: center;
}
.clock h2 {
  justify-self: start;
}
.rhythm__side {
  display: grid;
  gap: var(--gap);
  align-content: start;
}
.rhythm__h {
  margin-bottom: 20px;
}
@media (max-width: 900px) {
  .rhythm__top {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
