<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import BarChart from '@/components/charts/BarChart.vue'
import ListSkeleton from '@/components/stats/ListSkeleton.vue'
import PeriodSwitcher from '@/components/stats/PeriodSwitcher.vue'
import StatFigure from '@/components/stats/StatFigure.vue'
import TrackList from '@/components/stats/TrackList.vue'
import Artwork from '@/components/ui/Artwork.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import QueryState from '@/components/ui/QueryState.vue'
import Skeleton from '@/components/ui/Skeleton.vue'
import WaveBackground from '@/components/ui/WaveBackground.vue'
import { isNotFound } from '@/api/client'
import NotFoundState from '@/components/ui/NotFoundState.vue'
import { useDocumentTitle } from '@/composables/useDocumentTitle'
import { usePeriod } from '@/composables/usePeriod'
import { useArtistDetail } from '@/composables/useStats'
import { formatDate, formatDuration, formatPercent, shortMonth } from '@/utils/format'
import { addDays, localTimeZone, rangeToParams, startOfDay } from '@/utils/period'

const route = useRoute()
const id = computed(() => String(route.params.id ?? ''))
const { key, params, label, range, description } = usePeriod()
const detail = useArtistDetail(id, params)
const d = computed(() => detail.data.value)
const notFound = computed(() => isNotFound(detail.error.value))
useDocumentTitle(() => d.value?.artist.name ?? (notFound.value ? 'Artist not found' : null))

// The month chart always spans at least the last 12 months (all time when that is longer),
// with the months of the selected period highlighted. A 4-week period would otherwise be a
// single full-width bar.
const tz = localTimeZone()
const chartParams = computed(() => {
  if (key.value === 'all') return params.value
  const today = startOfDay(new Date())
  const to = addDays(today, 1)
  // the current month and the 11 before it
  const from = new Date(today.getFullYear(), today.getMonth() - 11, 1)
  return { ...rangeToParams({ from: from < range.value.from ? from : range.value.from, to }), tz }
})
const chart = useArtistDetail(id, chartParams)
const chartPoints = computed(() => chart.data.value?.timeline ?? [])
const monthLabels = computed(() =>
  chartPoints.value.map((p) => {
    const m = shortMonth(p.start)
    return m === 'Jan' ? `${m} ${new Date(p.start).getFullYear() % 100}` : m
  }),
)
const selected = computed(() =>
  chartPoints.value.map((p) => {
    const start = new Date(p.start)
    const end = new Date(start.getFullYear(), start.getMonth() + 1, 1)
    return start < range.value.to && end > range.value.from
  }),
)
const labelEvery = computed(() => Math.max(1, Math.ceil(chartPoints.value.length / 12)))
</script>

<template>
  <NotFoundState
    v-if="notFound"
    title="This artist isn't in your history"
    text="Either the link is wrong, or nobody on this server has played them yet."
    icon="music"
  >
    <BaseButton to="/explore?tab=artists" variant="primary" size="lg" icon="search"
      >Browse your artists</BaseButton
    >
    <BaseButton to="/" variant="secondary" size="lg" icon="home">Back home</BaseButton>
  </NotFoundState>
  <div v-else>
    <section class="ahero">
      <WaveBackground
        :seed="21"
        :coverage="0.5"
        :palette="['var(--wave-1)', 'var(--wave-2)', 'var(--wave-3)']"
      />
      <div class="container ahero__inner">
        <div class="ahero__art">
          <Skeleton
            v-if="detail.isPending.value"
            width="100%"
            height="auto"
            radius="var(--radius-lg)"
            class="ahero__sk"
          />
          <Artwork
            v-else
            :src="d?.artist.image_url"
            :alt="d ? d.artist.name : ''"
            radius="var(--radius-lg)"
            eager
          />
        </div>
        <div class="ahero__text">
          <p class="ahero__kicker">Artist</p>
          <h1 class="ahero__name">{{ d?.artist.name ?? '\u00a0' }}</h1>
          <ul v-if="d?.artist.genres.length" class="ahero__genres">
            <li v-for="g in d.artist.genres" :key="g">{{ g }}</li>
          </ul>
          <BaseButton
            v-if="d"
            :href="`https://open.spotify.com/artist/${d.artist.id}`"
            variant="primary"
            icon="external"
            >Open in Spotify</BaseButton
          >
        </div>
      </div>
    </section>

    <div class="container">
      <PeriodSwitcher />
      <QueryState
        :loading="detail.isPending.value"
        :error="detail.error.value"
        @retry="detail.refetch()"
      >
        <template #loading><ListSkeleton variant="figures" :rows="4" class="section" /></template>
        <template v-if="d">
          <dl class="afigs section">
            <StatFigure
              label="Your listening time"
              :value="d.minutes"
              :format="formatDuration"
              tone="green"
              :note="`${formatPercent(d.share)} of your listening · ${label} (${description})`"
            />
            <StatFigure
              label="Plays"
              :value="d.plays"
              :note="
                d.rank ? `Number ${d.rank} among your artists` : 'Not in your top list this period'
              "
            />
            <StatFigure
              label="Your listener rank"
              :value="d.listener_rank ?? 0"
              :format="(n) => (d?.listener_rank ? `#${Math.round(n)}` : '–')"
              tone="yellow"
              :note="`among ${d.listeners} public listeners`"
            />
            <div class="stat-dates">
              <dt>First played</dt>
              <dd>{{ d.first_played ? formatDate(d.first_played) : 'Not yet' }}</dd>
              <dt>Last played</dt>
              <dd>{{ d.last_played ? formatDate(d.last_played) : 'Not yet' }}</dd>
            </div>
          </dl>

          <section class="section card" aria-labelledby="months-title">
            <div class="section-head">
              <h2 id="months-title">Month by month</h2>
              <span class="muted" data-testid="artist-chart-scope">{{
                key === 'all' ? 'All time' : 'Last 12 months · selected period highlighted'
              }}</span>
            </div>
            <BarChart
              v-if="chartPoints.length"
              :values="chartPoints.map((p) => p.minutes)"
              :labels="monthLabels"
              :label-every="labelEvery"
              :marked="selected"
              :show-peak="false"
              label="Minutes per month with this artist"
              :height="180"
            />
          </section>

          <section class="section" aria-labelledby="att-title">
            <h2 id="att-title" class="artist__h">Your top tracks by {{ d.artist.name }}</h2>
            <TrackList v-if="d.top_tracks.length" :tracks="d.top_tracks" :show-artist="false" />
            <EmptyState
              v-else
              title="No plays in this period"
              text="Try a longer period to see your favourites."
            />
          </section>
        </template>
      </QueryState>
    </div>
  </div>
</template>

<style scoped>
.ahero {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  padding: clamp(32px, 5vw, 64px) 0 clamp(80px, 9vw, 120px);
}
.ahero__inner {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: minmax(160px, 300px) minmax(0, 1fr);
  gap: clamp(20px, 4vw, 48px);
  align-items: end;
}
.ahero__art {
  box-shadow: var(--shadow);
  border-radius: var(--radius-lg);
}
.ahero__sk {
  aspect-ratio: 1;
}
.ahero__text {
  display: grid;
  gap: 14px;
  justify-items: start;
}
.ahero__kicker {
  font-weight: 700;
  color: var(--accent-text);
}
.ahero__name {
  font-size: clamp(2.75rem, 1.5rem + 5vw, 5.5rem);
  line-height: 0.98;
  overflow-wrap: anywhere;
}
.ahero__genres {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.ahero__genres li {
  padding: 8px 16px;
  border-radius: var(--radius-pill);
  background: var(--surface-2);
  font-weight: 600;
  text-transform: capitalize;
}
@media (max-width: 640px) {
  .ahero__inner {
    grid-template-columns: minmax(0, 1fr);
  }
  .ahero__art {
    width: min(70vw, 280px);
  }
}
.afigs {
  display: grid;
  gap: var(--gap);
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  margin-top: 28px;
}
.stat-dates {
  display: grid;
  gap: 4px;
  padding: 24px;
  border-radius: var(--radius-lg);
  background: var(--surface);
}
.stat-dates dt {
  color: var(--text-2);
  font-weight: 700;
}
.stat-dates dd {
  margin: 0 0 10px;
  font-weight: 800;
  font-size: 1.375rem;
}
.artist__h {
  margin-bottom: 20px;
}
</style>
