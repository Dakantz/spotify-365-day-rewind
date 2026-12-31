<script setup lang="ts">
import { computed } from 'vue'
import BarList from '@/components/charts/BarList.vue'
import TimelineChart from '@/components/charts/TimelineChart.vue'
import PageHero from '@/components/layout/PageHero.vue'
import AlbumGrid from '@/components/stats/AlbumGrid.vue'
import ArtistGrid from '@/components/stats/ArtistGrid.vue'
import KeyFigures from '@/components/stats/KeyFigures.vue'
import ListSkeleton from '@/components/stats/ListSkeleton.vue'
import NowPlayingStrip from '@/components/stats/NowPlayingStrip.vue'
import PeriodSwitcher from '@/components/stats/PeriodSwitcher.vue'
import RecentList from '@/components/stats/RecentList.vue'
import RewindCta from '@/components/stats/RewindCta.vue'
import TrackList from '@/components/stats/TrackList.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import QueryState from '@/components/ui/QueryState.vue'
import { useMe } from '@/composables/useMe'
import { usePeriod } from '@/composables/usePeriod'
import {
  useRecent,
  useSummary,
  useTimeline,
  useTopAlbums,
  useTopArtists,
  useTopGenres,
  useTopTracks,
} from '@/composables/useStats'
import { firstName, formatDuration, formatPercent } from '@/utils/format'

const { data: me } = useMe()
const { params, scale, label } = usePeriod()

const summary = useSummary(params)
const timeline = useTimeline(computed(() => ({ ...params.value, scale: scale.value })))
const artists = useTopArtists(computed(() => ({ ...params.value, limit: 7 })))
const tracks = useTopTracks(computed(() => ({ ...params.value, limit: 10 })))
const albums = useTopAlbums(computed(() => ({ ...params.value, limit: 10 })))
const genres = useTopGenres(computed(() => ({ ...params.value, limit: 6 })))
const recent = useRecent(8)

const greeting = computed(() => {
  const h = new Date().getHours()
  const part =
    h < 5 ? 'Up late' : h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening'
  return me.value ? `${part}, ${firstName(me.value.name)}` : part
})
const genreItems = computed(() =>
  (genres.data.value ?? []).map((g) => ({
    key: g.genre,
    label: g.genre,
    value: g.minutes,
    display: `${formatPercent(g.share)} · ${formatDuration(g.minutes)}`,
  })),
)
const isEmpty = computed(() => summary.data.value?.plays === 0)
</script>

<template>
  <div class="dash">
    <PageHero :title="greeting" lead="Here is what your listening looks like." :seed="5">
      <div class="dash__hero-extra">
        <NowPlayingStrip class="dash__np" />
        <PeriodSwitcher />
      </div>
    </PageHero>

    <div class="container">
      <section aria-labelledby="figures-title">
        <h2 id="figures-title" class="visually-hidden">Key figures</h2>
        <QueryState
          :loading="summary.isPending.value"
          :error="summary.error.value"
          :empty="isEmpty"
          empty-title="No plays in this period"
          @retry="summary.refetch()"
        >
          <template #loading><ListSkeleton variant="figures" :rows="4" /></template>
          <KeyFigures v-if="summary.data.value" :summary="summary.data.value" />
        </QueryState>
      </section>

      <section class="section card" aria-labelledby="timeline-title">
        <div class="section-head">
          <h2 id="timeline-title">Minutes over time</h2>
          <span class="muted">{{ label }}</span>
        </div>
        <QueryState
          :loading="timeline.isPending.value"
          :error="timeline.error.value"
          @retry="timeline.refetch()"
        >
          <template #loading><ListSkeleton variant="chart" /></template>
          <TimelineChart
            v-if="timeline.data.value"
            :points="timeline.data.value.points"
            :scale="timeline.data.value.scale"
          />
        </QueryState>
      </section>

      <section class="section" aria-labelledby="artists-title">
        <div class="section-head">
          <h2 id="artists-title">Top artists</h2>
          <BaseButton to="/explore?tab=artists" variant="ghost" size="sm" icon-right="arrowRight"
            >See all</BaseButton
          >
        </div>
        <QueryState
          :loading="artists.isPending.value"
          :error="artists.error.value"
          :empty="artists.data.value?.length === 0"
          @retry="artists.refetch()"
        >
          <template #loading><ListSkeleton variant="grid" :rows="6" /></template>
          <ArtistGrid :artists="artists.data.value ?? []" />
        </QueryState>
      </section>

      <div class="dash__split section">
        <section aria-labelledby="tracks-title">
          <div class="section-head">
            <h2 id="tracks-title">Top tracks</h2>
            <BaseButton to="/explore?tab=tracks" variant="ghost" size="sm" icon-right="arrowRight"
              >See all</BaseButton
            >
          </div>
          <QueryState
            :loading="tracks.isPending.value"
            :error="tracks.error.value"
            :empty="tracks.data.value?.length === 0"
            @retry="tracks.refetch()"
          >
            <template #loading><ListSkeleton :rows="6" /></template>
            <TrackList :tracks="tracks.data.value ?? []" />
          </QueryState>
        </section>
        <div class="dash__side">
          <section class="card" aria-labelledby="genres-title">
            <h2 id="genres-title" class="dash__h">Genres</h2>
            <QueryState
              :loading="genres.isPending.value"
              :error="genres.error.value"
              :empty="genreItems.length === 0"
              @retry="genres.refetch()"
            >
              <template #loading><ListSkeleton :rows="4" /></template>
              <BarList :items="genreItems" />
            </QueryState>
          </section>
          <section class="card" aria-labelledby="recent-title">
            <h2 id="recent-title" class="dash__h">Recently played</h2>
            <QueryState
              :loading="recent.isPending.value"
              :error="recent.error.value"
              :empty="recent.data.value?.length === 0"
              @retry="recent.refetch()"
            >
              <template #loading><ListSkeleton :rows="4" /></template>
              <RecentList :plays="recent.data.value ?? []" />
            </QueryState>
          </section>
        </div>
      </div>

      <section class="section" aria-labelledby="albums-title">
        <div class="section-head"><h2 id="albums-title">Top albums</h2></div>
        <QueryState
          :loading="albums.isPending.value"
          :error="albums.error.value"
          :empty="albums.data.value?.length === 0"
          @retry="albums.refetch()"
        >
          <template #loading><ListSkeleton variant="grid" :rows="5" /></template>
          <AlbumGrid :albums="albums.data.value ?? []" />
        </QueryState>
      </section>

      <div class="section"><RewindCta /></div>
    </div>
  </div>
</template>

<style scoped>
.dash__hero-extra {
  display: grid;
  gap: 24px;
}
.dash__np {
  max-width: 520px;
}
.dash__split {
  display: grid;
  gap: var(--section) var(--gap);
  grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr);
  align-items: start;
}
.dash__side {
  display: grid;
  gap: var(--gap);
}
.dash__h {
  margin-bottom: 20px;
}
@media (max-width: 980px) {
  .dash__split {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
