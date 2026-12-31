<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { computed, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { api } from '@/api/client'
import type { ArtistRef, PublicUser } from '@/api/types'
import PageHero from '@/components/layout/PageHero.vue'
import ArtistGrid from '@/components/stats/ArtistGrid.vue'
import ListSkeleton from '@/components/stats/ListSkeleton.vue'
import PeriodSwitcher from '@/components/stats/PeriodSwitcher.vue'
import StatFigure from '@/components/stats/StatFigure.vue'
import TrackList from '@/components/stats/TrackList.vue'
import Artwork from '@/components/ui/Artwork.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import QueryState from '@/components/ui/QueryState.vue'
import SearchBox from '@/components/ui/SearchBox.vue'
import { usePeriod } from '@/composables/usePeriod'
import { useSummary, useTopArtists, useTopTracks } from '@/composables/useStats'
import { formatPlays, formatDuration } from '@/utils/format'

const router = useRouter()
const { params } = usePeriod()
const globalParams = computed(() => ({ ...params.value, scope: 'global' as const }))
const summary = useSummary(globalParams)
const artists = useTopArtists(computed(() => ({ ...globalParams.value, limit: 6 })))
const tracks = useTopTracks(computed(() => ({ ...globalParams.value, limit: 5 })))

const artistFilter = ref<ArtistRef | null>(null)
const board = useQuery({
  queryKey: ['leaderboard', params, artistFilter],
  queryFn: () => api.leaderboard({ ...params.value, artist_id: artistFilter.value?.id, limit: 25 }),
})

const searchUsers = (q: string) => api.searchUsers(q)
const searchArtists = (q: string) => api.searchArtists(q)
</script>

<template>
  <div>
    <PageHero
      title="Community"
      lead="How everyone on this Rewind server listens — and how you stack up."
      :seed="17"
    >
      <PeriodSwitcher />
    </PageHero>

    <div class="container">
      <section aria-labelledby="global-title">
        <h2 id="global-title" class="visually-hidden">Everyone together</h2>
        <QueryState
          :loading="summary.isPending.value"
          :error="summary.error.value"
          @retry="summary.refetch()"
        >
          <template #loading><ListSkeleton variant="figures" :rows="3" /></template>
          <dl v-if="summary.data.value" class="gfigs">
            <StatFigure
              label="Listening time, everyone"
              :value="summary.data.value.minutes"
              :format="formatDuration"
              tone="green"
            />
            <StatFigure label="Plays, all listeners" :value="summary.data.value.plays" />
            <StatFigure
              label="Artists heard"
              :value="summary.data.value.unique_artists"
              tone="lilac"
            />
          </dl>
        </QueryState>
      </section>

      <section class="section" aria-labelledby="gartists-title">
        <h2 id="gartists-title" class="comm__h">Everyone's top artists</h2>
        <QueryState
          :loading="artists.isPending.value"
          :error="artists.error.value"
          :empty="artists.data.value?.length === 0"
          @retry="artists.refetch()"
        >
          <template #loading><ListSkeleton variant="grid" :rows="6" /></template>
          <ArtistGrid :artists="artists.data.value ?? []" :feature="false" />
        </QueryState>
      </section>

      <div class="comm__split section">
        <section class="card" aria-labelledby="board-title">
          <div class="section-head">
            <h2 id="board-title">Leaderboard</h2>
            <span class="muted">{{
              artistFilter ? `Time with ${artistFilter.name}` : 'Listening time'
            }}</span>
          </div>
          <div class="comm__filter">
            <SearchBox
              label="Filter by artist"
              placeholder="Filter by artist"
              :search="searchArtists"
              :item-key="(a) => a.id"
              @select="artistFilter = $event"
            >
              <template #item="{ item }">
                <Artwork :src="item.image_url" :size="40" round />
                <span>{{ item.name }}</span>
              </template>
            </SearchBox>
            <BaseButton
              v-if="artistFilter"
              variant="ghost"
              size="sm"
              icon="close"
              @click="artistFilter = null"
              >{{ artistFilter.name }}</BaseButton
            >
          </div>
          <QueryState
            :loading="board.isPending.value"
            :error="board.error.value"
            :empty="board.data.value?.length === 0"
            :empty-title="
              artistFilter ? `Nobody played ${artistFilter.name}` : 'No public listeners yet'
            "
            :empty-text="
              artistFilter
                ? 'No public listener played this artist in this period. Try another artist or a longer period.'
                : 'Leaderboards show people with a public profile. Turn yours on in Settings.'
            "
            empty-icon="users"
            @retry="board.refetch()"
          >
            <template #loading><ListSkeleton :rows="6" /></template>
            <ol class="board" data-testid="leaderboard">
              <li
                v-for="e in board.data.value ?? []"
                :key="e.user.id"
                class="board__row"
                :class="{ 'is-me': e.is_me }"
              >
                <span class="board__rank">{{ e.rank }}</span>
                <Artwork :src="e.user.image_url" :size="48" round />
                <RouterLink :to="`/u/${e.user.id}`" class="board__name"
                  >{{ e.user.name
                  }}<span v-if="e.is_me" class="board__you">&nbsp;(you)</span></RouterLink
                >
                <span class="board__val"
                  ><strong>{{ formatDuration(e.minutes) }}</strong
                  ><span class="muted">{{ formatPlays(e.plays) }}</span></span
                >
              </li>
            </ol>
          </QueryState>
        </section>

        <div class="comm__side">
          <section class="card" aria-labelledby="find-title">
            <h2 id="find-title" class="comm__h">Find people</h2>
            <p class="muted comm__sub">Search public profiles and compare your taste.</p>
            <SearchBox
              label="Search people"
              placeholder="Search by name"
              :search="searchUsers"
              :item-key="(u: PublicUser) => u.id"
              data-testid="user-search"
              @select="router.push(`/u/${$event.id}`)"
            >
              <template #item="{ item }">
                <Artwork :src="item.image_url" :size="40" round />
                <span>{{ item.name }}</span>
              </template>
            </SearchBox>
          </section>
          <section class="card" aria-labelledby="gtracks-title">
            <h2 id="gtracks-title" class="comm__h">Everyone's top tracks</h2>
            <QueryState
              :loading="tracks.isPending.value"
              :error="tracks.error.value"
              :empty="tracks.data.value?.length === 0"
              @retry="tracks.refetch()"
            >
              <template #loading><ListSkeleton :rows="5" /></template>
              <TrackList :tracks="tracks.data.value ?? []" />
            </QueryState>
          </section>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.gfigs {
  display: grid;
  gap: var(--gap);
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  margin: 0;
}
.comm__h {
  margin-bottom: 20px;
}
.comm__sub {
  margin: -12px 0 16px;
}
.comm__split {
  display: grid;
  gap: var(--gap);
  grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr);
  align-items: start;
}
.comm__side {
  display: grid;
  gap: var(--gap);
}
@media (max-width: 980px) {
  .comm__split {
    grid-template-columns: minmax(0, 1fr);
  }
}
.comm__filter {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
  margin-bottom: 20px;
}
.board {
  display: grid;
  gap: 4px;
}
.board__row {
  display: grid;
  grid-template-columns: 36px 48px minmax(0, 1fr) auto;
  gap: 12px;
  align-items: center;
  min-height: 64px;
  padding: 6px 12px 6px 6px;
  border-radius: var(--radius);
}
.board__row.is-me {
  background: var(--accent);
  color: var(--on-accent);
}
.board__row.is-me .muted {
  color: inherit;
  opacity: 0.8;
}
.board__rank {
  text-align: center;
  font-weight: 800;
  font-size: 1.25rem;
}
.board__name {
  font-weight: 700;
  text-decoration: none;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  min-height: var(--tap);
  display: flex;
  align-items: center;
}
.board__name:hover {
  text-decoration: underline;
}
.board__val {
  display: grid;
  justify-items: end;
  font-size: 0.9375rem;
  white-space: nowrap;
}
</style>
