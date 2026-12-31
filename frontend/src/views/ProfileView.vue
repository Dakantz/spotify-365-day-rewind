<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '@/api/client'
import PageHero from '@/components/layout/PageHero.vue'
import ArtistGrid from '@/components/stats/ArtistGrid.vue'
import ListSkeleton from '@/components/stats/ListSkeleton.vue'
import RecentList from '@/components/stats/RecentList.vue'
import TrackList from '@/components/stats/TrackList.vue'
import Artwork from '@/components/ui/Artwork.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import QueryState from '@/components/ui/QueryState.vue'
import { useMe } from '@/composables/useMe'
import { isNotFound } from '@/api/client'
import NotFoundState from '@/components/ui/NotFoundState.vue'
import { useDocumentTitle } from '@/composables/useDocumentTitle'
import { formatDuration } from '@/utils/format'

const route = useRoute()
const id = computed(() => String(route.params.id ?? ''))
const { data: me } = useMe()
const profile = useQuery({ queryKey: ['profile', id], queryFn: () => api.user(id.value) })
const isMe = computed(() => me.value?.id === id.value)
const p = computed(() => profile.data.value)
const notFound = computed(() => isNotFound(profile.error.value))
useDocumentTitle(() => p.value?.user.name ?? (notFound.value ? 'Profile not found' : null))
</script>

<template>
  <NotFoundState
    v-if="notFound"
    title="This profile isn't available"
    text="The person may have made their profile private, or the link is wrong."
    icon="user"
  >
    <BaseButton to="/community" variant="primary" size="lg" icon="users">Find people</BaseButton>
    <BaseButton to="/" variant="secondary" size="lg" icon="home">Back home</BaseButton>
  </NotFoundState>
  <div v-else>
    <QueryState
      :loading="profile.isPending.value"
      :error="profile.error.value"
      @retry="profile.refetch()"
    >
      <template #loading
        ><div class="container section"><ListSkeleton variant="figures" :rows="2" /></div
      ></template>
      <template v-if="p">
        <PageHero
          :title="p.user.name"
          :lead="`${formatDuration(p.minutes_30d)} of music in the last 30 days · profiles always show the last 30 days`"
          :seed="23"
        >
          <template #before
            ><Artwork :src="p.user.image_url" :alt="''" :size="112" round class="prof__avatar"
          /></template>
          <BaseButton
            v-if="!isMe"
            :to="`/compare/${p.user.id}`"
            variant="primary"
            size="lg"
            icon="heart"
            data-testid="compare-cta"
            >Compare your taste</BaseButton
          >
          <BaseButton v-else to="/settings" variant="ghost" size="lg" icon="settings"
            >Profile settings</BaseButton
          >
        </PageHero>
        <div class="container">
          <section class="prof__first" aria-labelledby="partists">
            <h2 id="partists" class="prof__h">Top artists</h2>
            <ArtistGrid :artists="p.top_artists" />
          </section>
          <div class="prof__split section">
            <section aria-labelledby="ptracks">
              <h2 id="ptracks" class="prof__h">Top tracks</h2>
              <TrackList :tracks="p.top_tracks" />
            </section>
            <section class="card" aria-labelledby="precent">
              <h2 id="precent" class="prof__h">Recently played</h2>
              <RecentList :plays="p.recent" />
            </section>
          </div>
        </div>
      </template>
    </QueryState>
  </div>
</template>

<style scoped>
.prof__avatar {
  box-shadow: var(--shadow);
  margin-bottom: 8px;
}
.prof__h {
  margin-bottom: 20px;
}
.prof__first {
  margin-top: 8px;
}
.prof__split {
  display: grid;
  gap: var(--gap);
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 380px), 1fr));
  align-items: start;
}
</style>
