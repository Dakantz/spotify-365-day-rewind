<script setup lang="ts">
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import { computed, watchEffect } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '@/api/client'
import StoryPlayer from '@/components/story/StoryPlayer.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import WaveBackground from '@/components/ui/WaveBackground.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { addDays, localTimeZone, startOfDay } from '@/utils/period'

/** Length of the "recent" rewind; same span as the "4 weeks" period everywhere else. */
const RECENT_DAYS = 28

const route = useRoute()
const router = useRouter()
const tz = localTimeZone()

/** 'recent' (last 4 weeks) or a year */
const period = computed(() => {
  const p = route.params.year
  const v = Array.isArray(p) ? p[0] : p
  if (!v) return String(new Date().getFullYear())
  return v
})

const years = useQuery({
  queryKey: ['rewind-years'],
  queryFn: () => api.rewindYears(),
  staleTime: 10 * 60_000,
})

const rewind = useQuery({
  queryKey: ['rewind', period, tz],
  queryFn: () => {
    if (period.value === 'recent') {
      const to = addDays(startOfDay(new Date()), 1)
      return api.rewind({
        from: addDays(to, -RECENT_DAYS).toISOString(),
        to: to.toISOString(),
        tz,
      })
    }
    return api.rewind({ year: Number(period.value), tz })
  },
  staleTime: 5 * 60_000,
  // keep showing the current story while another year loads
  placeholderData: keepPreviousData,
})

/** A rewind with nothing but intro/outro has no plays behind it. */
const hasPlays = computed(() =>
  (rewind.data.value?.slides ?? []).some((s) => s.kind !== 'intro' && s.kind !== 'outro'),
)
const heading = computed(() =>
  period.value === 'recent' ? 'Your last 4 weeks' : (rewind.data.value?.title ?? ''),
)
watchEffect(() => {
  document.title = heading.value ? `${heading.value} · Rewind` : 'Your Rewind · Rewind'
})

const periods = computed(() => [
  { value: 'recent', label: 'Last 4 weeks' },
  ...(years.data.value?.years ?? [Number(period.value) || new Date().getFullYear()]).map((y) => ({
    value: String(y),
    label: String(y),
  })),
])

function close() {
  if (window.history.state?.back) router.back()
  else router.push('/')
}
function changePeriod(value: string) {
  router.replace({ name: 'rewind', params: { year: value } })
}
</script>

<template>
  <StoryPlayer
    v-if="rewind.data.value && hasPlays"
    :key="rewind.data.value.start"
    :rewind="rewind.data.value"
    :heading="heading"
    :periods="periods"
    :period="period"
    @close="close"
    @update:period="changePeriod"
  />
  <div v-else class="rw-state">
    <WaveBackground :seed="9" :coverage="0.45" />
    <div class="rw-state__inner">
      <template v-if="rewind.isPending.value">
        <span class="rw-state__spinner" aria-hidden="true" />
        <h1 role="status">Rewinding the tape…</h1>
      </template>
      <ErrorState
        v-else-if="rewind.error.value"
        :error="rewind.error.value"
        title="Your Rewind did not load"
        @retry="rewind.refetch()"
      />
      <template v-else>
        <h1>Nothing to rewind {{ period === 'recent' ? 'yet' : `for ${period}` }}</h1>
        <EmptyState
          title="No plays in this period"
          :text="
            period === 'recent'
              ? 'New plays are collected every few minutes. Have older listening history? Import it from your Spotify data export.'
              : 'Pick another year, or import your older listening history from your Spotify data export.'
          "
          icon="story"
        >
          <BaseButton to="/import" variant="primary" icon="upload">Import your history</BaseButton>
        </EmptyState>
        <label v-if="periods.length > 1" class="rw-state__picker">
          <span>Choose a period</span>
          <select
            :value="period"
            @change="changePeriod(($event.target as HTMLSelectElement).value)"
          >
            <option v-for="p in periods" :key="p.value" :value="p.value">{{ p.label }}</option>
          </select>
        </label>
      </template>
      <BaseButton
        variant="secondary"
        size="lg"
        icon="close"
        data-testid="rewind-close"
        @click="close"
        >Close</BaseButton
      >
    </div>
  </div>
</template>

<style scoped>
.rw-state {
  position: fixed;
  inset: 0;
  display: grid;
  place-items: center;
  overflow: hidden;
  isolation: isolate;
  padding: 24px;
  background: var(--bg);
}
.rw-state__inner {
  position: relative;
  z-index: 1;
  display: grid;
  justify-items: center;
  gap: 18px;
  text-align: center;
  max-width: 560px;
}
.rw-state__picker {
  display: grid;
  gap: 6px;
  font-weight: 700;
}
.rw-state__picker select {
  min-height: var(--tap);
  padding: 0 16px;
  border: 2px solid var(--line-strong);
  border-radius: var(--radius-pill);
  background: var(--surface);
  font-weight: 700;
}
.rw-state__spinner {
  width: 56px;
  height: 56px;
  border: 6px solid var(--accent);
  border-right-color: transparent;
  border-radius: 50%;
  animation: spin 0.9s linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
