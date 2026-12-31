<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import BarList from '@/components/charts/BarList.vue'
import PageHero from '@/components/layout/PageHero.vue'
import AlbumGrid from '@/components/stats/AlbumGrid.vue'
import ArtistGrid from '@/components/stats/ArtistGrid.vue'
import ListSkeleton from '@/components/stats/ListSkeleton.vue'
import PeriodSwitcher from '@/components/stats/PeriodSwitcher.vue'
import StatFigure from '@/components/stats/StatFigure.vue'
import TrackList from '@/components/stats/TrackList.vue'
import Artwork from '@/components/ui/Artwork.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import QueryState from '@/components/ui/QueryState.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import { usePeriod } from '@/composables/usePeriod'
import {
  useDiscoveries,
  useRepeats,
  useSummary,
  useTopAlbums,
  useTopArtists,
  useTopGenres,
  useTopTracks,
  type TopKind,
} from '@/composables/useStats'
import {
  capitalize,
  formatDate,
  formatDuration,
  formatPercent,
  formatPlays,
  formatRelative,
} from '@/utils/format'

const PAGE = 20
const route = useRoute()
const router = useRouter()
const { params } = usePeriod()

const tabs: { value: TopKind; label: string }[] = [
  { value: 'tracks', label: 'Tracks' },
  { value: 'artists', label: 'Artists' },
  { value: 'albums', label: 'Albums' },
  { value: 'genres', label: 'Genres' },
]
const tab = ref<TopKind>(
  tabs.some((t) => t.value === route.query.tab) ? (route.query.tab as TopKind) : 'tracks',
)
const page = ref(0)
watch(tab, (t) => {
  page.value = 0
  router.replace({ query: { ...route.query, tab: t } })
})
watch(params, () => (page.value = 0))

const listParams = computed(() => ({ ...params.value, limit: PAGE, offset: page.value * PAGE }))
const tracks = useTopTracks(listParams, () => tab.value === 'tracks')
const artists = useTopArtists(listParams, () => tab.value === 'artists')
const albums = useTopAlbums(listParams, () => tab.value === 'albums')
const genres = useTopGenres(listParams, () => tab.value === 'genres')
const active = computed(() => ({ tracks, artists, albums, genres })[tab.value])
const rows = computed(() => (active.value.data.value ?? []) as unknown[])

const summary = useSummary(params)
const discoveries = useDiscoveries(computed(() => ({ ...params.value, limit: 8 })))
const repeats = useRepeats(computed(() => ({ ...params.value, limit: 6 })))

const genreItems = computed(() =>
  (genres.data.value ?? []).map((g) => ({
    key: g.genre,
    label: `${g.rank}. ${capitalize(g.genre)}`,
    value: g.minutes,
    display: `${formatPercent(g.share)} · ${formatDuration(g.minutes)}`,
  })),
)
</script>

<template>
  <div>
    <PageHero
      title="Explore"
      lead="Dig through everything you played — ranked, counted and sorted."
      :seed="13"
    >
      <PeriodSwitcher />
    </PageHero>

    <div class="container">
      <section v-if="summary.data.value" aria-labelledby="facts-title">
        <h2 id="facts-title" class="visually-hidden">Facts</h2>
        <dl class="facts">
          <StatFigure
            label="Explicit share"
            :value="summary.data.value.explicit_share * 100"
            :format="(n) => `${Math.round(n)}%`"
            tone="lilac"
            note="of your plays carry the explicit tag"
          />
          <StatFigure
            label="Average track length"
            :value="summary.data.value.avg_track_minutes"
            :format="(n) => `${n.toFixed(1)} min`"
            note="per play in this period"
          />
          <StatFigure
            label="New artists"
            :value="summary.data.value.new_artists"
            :tone="summary.data.value.new_artists > 0 ? 'yellow' : undefined"
            :note="
              summary.data.value.new_artists > 0
                ? 'played for the very first time'
                : 'no first-time artists in this period'
            "
          />
        </dl>
      </section>

      <section class="section" aria-labelledby="top-title">
        <div class="section-head">
          <h2 id="top-title">Top lists</h2>
          <SegmentedControl
            v-model="tab"
            :options="tabs"
            label="List type"
            data-testid="explore-tabs"
          />
        </div>
        <QueryState
          :loading="active.isPending.value"
          :error="active.error.value"
          :empty="rows.length === 0 && page === 0"
          @retry="active.refetch()"
        >
          <template #loading
            ><ListSkeleton
              :rows="8"
              :variant="tab === 'artists' || tab === 'albums' ? 'grid' : 'list'"
          /></template>
          <TrackList
            v-if="tab === 'tracks'"
            :tracks="tracks.data.value ?? []"
            class="explore__list"
          />
          <ArtistGrid
            v-else-if="tab === 'artists'"
            :artists="artists.data.value ?? []"
            :feature="false"
          />
          <AlbumGrid
            v-else-if="tab === 'albums'"
            :albums="albums.data.value ?? []"
            :scroll="false"
            class="explore__albums"
          />
          <template v-else>
            <BarList :items="genreItems" tone="yellow" class="explore__list" />
            <p class="muted explore__note">
              Share of your listening time. Artists can have several genres, so shares add up to
              more than 100%.
            </p>
          </template>
          <p v-if="rows.length === 0" class="muted explore__end">That is the end of the list.</p>
        </QueryState>
        <nav v-if="page > 0 || rows.length >= PAGE" class="pager" aria-label="Pages">
          <BaseButton
            icon="chevronLeft"
            :disabled="page === 0"
            class="pager__btn"
            label="Previous page"
            @click="page--"
            ><span class="pager__word">Previous</span></BaseButton
          >
          <span class="pager__label" aria-live="polite">{{
            rows.length ? `${page * PAGE + 1}–${page * PAGE + rows.length}` : 'End'
          }}</span>
          <BaseButton
            icon-right="chevronRight"
            :disabled="rows.length < PAGE"
            class="pager__btn"
            label="Next page"
            data-testid="next-page"
            @click="page++"
            ><span class="pager__word">Next</span></BaseButton
          >
        </nav>
      </section>

      <div class="explore__split section">
        <section class="card" aria-labelledby="disc-title">
          <div class="section-head">
            <h2 id="disc-title">Discoveries</h2>
            <span v-if="discoveries.data.value" class="muted"
              >{{ discoveries.data.value.count }} new
              {{ discoveries.data.value.count === 1 ? 'artist' : 'artists' }}</span
            >
          </div>
          <QueryState
            :loading="discoveries.isPending.value"
            :error="discoveries.error.value"
            :empty="discoveries.data.value?.count === 0"
            empty-title="No new artists"
            empty-text="Everything you played this period was already familiar."
            empty-icon="sparkle"
            @retry="discoveries.refetch()"
          >
            <template #loading><ListSkeleton :rows="4" /></template>
            <ul class="disc">
              <li v-for="d in discoveries.data.value?.artists ?? []" :key="d.artist.id">
                <RouterLink :to="`/artist/${d.artist.id}`" class="disc__row">
                  <Artwork :src="d.artist.image_url" :size="56" round />
                  <span class="disc__text"
                    ><strong>{{ d.artist.name }}</strong
                    ><span class="muted"
                      >First heard {{ formatRelative(d.first_played) }}</span
                    ></span
                  >
                  <span class="disc__plays">{{ formatPlays(d.plays) }}</span>
                </RouterLink>
              </li>
            </ul>
          </QueryState>
        </section>

        <section class="card" aria-labelledby="repeat-title">
          <h2 id="repeat-title" class="explore__h">On repeat</h2>
          <p class="muted explore__sub">Days you played one song again and again.</p>
          <QueryState
            :loading="repeats.isPending.value"
            :error="repeats.error.value"
            :empty="repeats.data.value?.length === 0"
            empty-icon="repeat"
            empty-title="No repeat days"
            @retry="repeats.refetch()"
          >
            <template #loading><ListSkeleton :rows="4" /></template>
            <ul class="disc">
              <li
                v-for="r in repeats.data.value ?? []"
                :key="r.date + r.track.id"
                class="disc__row"
              >
                <Artwork :src="r.track.image_url" :size="56" radius="12px" />
                <span class="disc__text"
                  ><strong>{{ r.track.name }}</strong
                  ><span class="muted"
                    >{{ r.track.artist_name }} · {{ formatDate(r.date) }}</span
                  ></span
                >
                <span class="disc__plays repeat-count">{{ r.plays }}×</span>
              </li>
            </ul>
          </QueryState>
        </section>
      </div>
    </div>
  </div>
</template>

<style scoped>
.facts {
  display: grid;
  gap: var(--gap);
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  margin: 0;
}
.explore__list {
  max-width: 820px;
}
.explore__note {
  margin-top: 16px;
  max-width: 820px;
  font-size: 0.9375rem;
}
.pager {
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  justify-content: center;
  gap: 16px;
  margin-top: 28px;
}
.pager__label {
  font-weight: 700;
  min-width: 5em;
  text-align: center;
  font-variant-numeric: tabular-nums;
}
@media (max-width: 520px) {
  .pager__word {
    display: none;
  }
  .pager__btn {
    padding: 0 16px;
  }
}
.explore__albums {
  grid-auto-flow: row;
  grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
  overflow: visible;
}
.explore__end {
  padding: 20px 0;
}
.explore__split {
  display: grid;
  gap: var(--gap);
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 380px), 1fr));
  align-items: start;
}
.explore__h {
  margin-bottom: 4px;
}
.explore__sub {
  margin-bottom: 16px;
}
.disc {
  display: grid;
  gap: 4px;
}
.disc__row {
  display: grid;
  grid-template-columns: 56px minmax(0, 1fr) auto;
  align-items: center;
  gap: 14px;
  min-height: 68px;
  padding: 6px 8px;
  border-radius: var(--radius);
  text-decoration: none;
}
a.disc__row:hover {
  background: var(--surface-2);
}
.disc__text {
  display: grid;
  min-width: 0;
}
.disc__text strong,
.disc__text span {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.disc__plays {
  font-weight: 700;
  white-space: nowrap;
}
.repeat-count {
  font-size: 1.5rem;
  font-weight: 800;
  color: var(--accent-text);
}
</style>
