<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { api } from '@/api/client'
import type { ArtistRef } from '@/api/types'
import MatchDial from '@/components/charts/MatchDial.vue'
import ListSkeleton from '@/components/stats/ListSkeleton.vue'
import PeriodSwitcher from '@/components/stats/PeriodSwitcher.vue'
import TrackList from '@/components/stats/TrackList.vue'
import Artwork from '@/components/ui/Artwork.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import QueryState from '@/components/ui/QueryState.vue'
import WaveBackground from '@/components/ui/WaveBackground.vue'
import { usePeriod } from '@/composables/usePeriod'
import { isNotFound } from '@/api/client'
import BaseButton from '@/components/ui/BaseButton.vue'
import NotFoundState from '@/components/ui/NotFoundState.vue'
import { useDocumentTitle } from '@/composables/useDocumentTitle'
import { firstName, formatDuration } from '@/utils/format'

const route = useRoute()
const id = computed(() => String(route.params.id ?? ''))
const { params } = usePeriod()
const cmp = useQuery({
  queryKey: ['compare', id, params],
  queryFn: () => api.compare(id.value, params.value),
})
const c = computed(() => cmp.data.value)
const notFound = computed(() => isNotFound(cmp.error.value))
useDocumentTitle(() =>
  c.value ? `You and ${firstName(c.value.other.name)}` : notFound.value ? 'Not found' : null,
)
const sharedMax = computed(() =>
  Math.max(1, ...(c.value?.shared_artists ?? []).flatMap((s) => [s.my_minutes, s.their_minutes])),
)
const verdict = computed(() => {
  const m = c.value?.match ?? 0
  return m >= 75
    ? 'Practically the same playlist'
    : m >= 50
      ? 'Strong overlap'
      : m >= 25
        ? 'Some common ground'
        : 'Opposites attract'
})
const groups = computed<{ title: string; list: ArtistRef[]; tone: string }[]>(() =>
  c.value
    ? [
        { title: 'Only you', list: c.value.only_me, tone: 'green' },
        { title: `Only ${firstName(c.value.other.name)}`, list: c.value.only_them, tone: 'coral' },
      ]
    : [],
)
</script>

<template>
  <NotFoundState
    v-if="notFound"
    title="Can't compare with this person"
    text="Comparisons work with public profiles only. The profile may be private, or the link is wrong."
    icon="users"
  >
    <BaseButton to="/community" variant="primary" size="lg" icon="users">Find people</BaseButton>
  </NotFoundState>
  <div v-else>
    <QueryState :loading="cmp.isPending.value" :error="cmp.error.value" @retry="cmp.refetch()">
      <template #loading
        ><div class="container section"><ListSkeleton variant="chart" /></div
      ></template>
      <template v-if="c">
        <section class="chero">
          <WaveBackground :seed="29" :coverage="0.5" />
          <div class="container chero__inner">
            <div class="chero__people">
              <Artwork :src="c.me.image_url" :size="88" round />
              <span class="chero__amp" aria-hidden="true">+</span>
              <Artwork :src="c.other.image_url" :size="88" round />
            </div>
            <h1 class="chero__title">You and {{ firstName(c.other.name) }}</h1>
            <MatchDial :value="c.match" data-testid="match-dial" />
            <p class="chero__verdict">{{ verdict }}</p>
          </div>
        </section>

        <div class="container">
          <PeriodSwitcher />
          <section class="section card" aria-labelledby="shared-title">
            <div class="section-head">
              <h2 id="shared-title">Shared artists</h2>
              <div class="legend" aria-hidden="true">
                <span><i class="sw sw--me" />You</span>
                <span><i class="sw sw--them" />{{ firstName(c.other.name) }}</span>
              </div>
            </div>
            <EmptyState
              v-if="!c.shared_artists.length"
              title="No shared artists yet"
              icon="users"
            />
            <ul class="shared">
              <li v-for="s in c.shared_artists" :key="s.artist.id" class="shared__row">
                <RouterLink :to="`/artist/${s.artist.id}`" class="shared__who">
                  <Artwork :src="s.artist.image_url" :size="52" round />
                  <span>{{ s.artist.name }}</span>
                </RouterLink>
                <div class="shared__bars">
                  <div class="shared__bar">
                    <span
                      class="sw--me"
                      :style="{ width: `${(s.my_minutes / sharedMax) * 100}%` }"
                    /><em>You · {{ formatDuration(s.my_minutes) }}</em>
                  </div>
                  <div class="shared__bar">
                    <span
                      class="sw--them"
                      :style="{ width: `${(s.their_minutes / sharedMax) * 100}%` }"
                    /><em>{{ firstName(c.other.name) }} · {{ formatDuration(s.their_minutes) }}</em>
                  </div>
                </div>
              </li>
            </ul>
          </section>

          <div class="cmp__split section">
            <section v-for="g in groups" :key="g.title" class="card" :aria-label="g.title">
              <h2 class="cmp__h">{{ g.title }}</h2>
              <ul class="chips">
                <li v-for="a in g.list" :key="a.id">
                  <RouterLink :to="`/artist/${a.id}`" class="chip" :class="`chip--${g.tone}`">
                    <Artwork :src="a.image_url" :size="36" round />{{ a.name }}
                  </RouterLink>
                </li>
              </ul>
              <p v-if="!g.list.length" class="muted">
                Every top artist here is shared — you two overlap completely this period.
              </p>
            </section>
          </div>

          <section v-if="c.shared_tracks.length" class="section" aria-labelledby="st-title">
            <h2 id="st-title" class="cmp__h">Songs you both love</h2>
            <TrackList :tracks="c.shared_tracks" />
          </section>
        </div>
      </template>
    </QueryState>
  </div>
</template>

<style scoped>
.chero {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  padding: 40px 0 100px;
}
.chero__inner {
  position: relative;
  z-index: 1;
  display: grid;
  justify-items: center;
  gap: 16px;
  text-align: center;
}
.chero__people {
  display: flex;
  align-items: center;
  gap: 12px;
}
.chero__amp {
  font-size: 2rem;
  font-weight: 800;
}
.chero__title {
  font-size: var(--fs-display);
}
.chero__verdict {
  font-size: 1.375rem;
  font-weight: 800;
}
.legend {
  display: flex;
  gap: 16px;
  font-weight: 600;
}
.legend span {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}
.sw {
  display: inline-block;
  width: 14px;
  height: 14px;
  border-radius: 4px;
}
.sw--me {
  background: var(--accent);
}
.sw--them {
  background: var(--coral);
}
.shared {
  display: grid;
  gap: 18px;
}
.shared__row {
  display: grid;
  grid-template-columns: minmax(0, 240px) minmax(0, 1fr);
  gap: 16px;
  align-items: center;
}
.shared__who {
  display: flex;
  align-items: center;
  gap: 12px;
  font-weight: 700;
  text-decoration: none;
  min-width: 0;
}
.shared__who span {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.shared__bars {
  display: grid;
  gap: 6px;
}
.shared__bar {
  display: flex;
  align-items: center;
  gap: 10px;
}
.shared__bar span {
  height: 14px;
  min-width: 4px;
  border-radius: 999px;
}
.shared__bar em {
  font-style: normal;
  font-size: 0.875rem;
  color: var(--text-2);
  white-space: nowrap;
}
@media (max-width: 640px) {
  .shared__row {
    grid-template-columns: minmax(0, 1fr);
  }
}
.cmp__split {
  display: grid;
  gap: var(--gap);
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr));
}
.cmp__h {
  margin-bottom: 18px;
}
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.chip {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  min-height: 52px;
  padding: 6px 18px 6px 8px;
  border-radius: var(--radius-pill);
  font-weight: 700;
  text-decoration: none;
}
.chip--green {
  background: var(--field-green);
  color: var(--field-ink);
}
.chip--coral {
  background: var(--coral);
  color: var(--on-coral);
}
</style>
