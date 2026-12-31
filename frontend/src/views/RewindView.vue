<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '@/api/client'
import StoryPlayer from '@/components/story/StoryPlayer.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import WaveBackground from '@/components/ui/WaveBackground.vue'
import { addDays, localTimeZone, startOfDay } from '@/utils/period'

const route = useRoute()
const router = useRouter()
const tz = localTimeZone()

/** 'recent' (last 30 days) or a year */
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
      return api.rewind({ from: addDays(to, -30).toISOString(), to: to.toISOString(), tz })
    }
    return api.rewind({ year: Number(period.value), tz })
  },
  staleTime: 5 * 60_000,
})

const periods = computed(() => [
  { value: 'recent', label: 'Last 30 days' },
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
    v-if="rewind.data.value && rewind.data.value.slides.length > 0"
    :key="period"
    :rewind="rewind.data.value"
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
        <h1>Nothing to rewind yet</h1>
        <p class="muted">
          There are no plays in this period. Your first plays arrive within 5 minutes of logging in.
        </p>
      </template>
      <BaseButton variant="ghost" size="lg" icon="close" @click="close">Close</BaseButton>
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
