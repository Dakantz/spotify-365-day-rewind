<script setup lang="ts">
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { ref } from 'vue'
import { api, ApiError } from '@/api/client'
import type { PlaylistOut } from '@/api/types'
import PageHero from '@/components/layout/PageHero.vue'
import PlaylistWizard from '@/components/playlists/PlaylistWizard.vue'
import { modeOf, refreshLabel, timespanLabel } from '@/components/playlists/options'
import ListSkeleton from '@/components/stats/ListSkeleton.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import Icon from '@/components/ui/Icon.vue'
import QueryState from '@/components/ui/QueryState.vue'
import { useToastStore } from '@/stores/toast'
import { formatRelative } from '@/utils/format'

const client = useQueryClient()
const toast = useToastStore()
const creating = ref(false)
const list = useQuery({ queryKey: ['playlists'], queryFn: () => api.playlists() })

const refresh = useMutation({
  mutationFn: (id: number) => api.refreshPlaylist(id),
  onSuccess: () => toast.show('Refresh queued — it will update in a minute.'),
  onError: (e) =>
    toast.show(
      e instanceof ApiError && e.status === 409
        ? 'Auto-refresh is off for this playlist.'
        : 'Could not refresh the playlist.',
      'error',
    ),
  onSettled: () => client.invalidateQueries({ queryKey: ['playlists'] }),
})
const stop = useMutation({
  mutationFn: (id: number) => api.deletePlaylist(id),
  onSuccess: () => toast.show('Auto-refresh stopped. The playlist stays in your library.'),
  onError: () => toast.show('Could not stop auto-refresh.', 'error'),
  onSettled: () => client.invalidateQueries({ queryKey: ['playlists'] }),
})

function onCreated(p: PlaylistOut) {
  creating.value = false
  toast.show(`“${p.params.name}” is ready in your library.`)
  client.invalidateQueries({ queryKey: ['playlists'] })
}
</script>

<template>
  <div>
    <PageHero
      title="Playlists"
      lead="Generated from your listening and kept fresh automatically."
      :seed="31"
    >
      <BaseButton
        v-if="!creating"
        variant="primary"
        size="lg"
        icon="plus"
        data-testid="new-playlist"
        @click="creating = true"
        >New playlist</BaseButton
      >
    </PageHero>

    <div class="container">
      <section v-if="creating" class="card wizard-card" aria-label="Create a playlist">
        <PlaylistWizard @created="onCreated" @cancel="creating = false" />
      </section>

      <section :class="{ section: creating }" aria-labelledby="pl-title">
        <h2 id="pl-title" class="pl__h">Your playlists</h2>
        <QueryState
          :loading="list.isPending.value"
          :error="list.error.value"
          :empty="list.data.value?.length === 0"
          empty-title="No playlists yet"
          empty-text="Create your first one — it takes about ten seconds."
          empty-icon="playlist"
          :period-bound="false"
          @retry="list.refetch()"
        >
          <template #empty>
            <EmptyState
              title="No playlists yet"
              text="Create your first one — it takes about ten seconds."
              icon="playlist"
            >
              <BaseButton
                v-if="!creating"
                variant="primary"
                size="lg"
                icon="plus"
                data-testid="empty-new-playlist"
                @click="creating = true"
                >New playlist</BaseButton
              >
            </EmptyState>
          </template>
          <template #loading><ListSkeleton :rows="3" /></template>
          <ul class="pl" data-testid="playlist-list">
            <li
              v-for="p in list.data.value ?? []"
              :key="p.id"
              class="pl__card"
              :class="`pl__card--${modeOf(p.params).tone}`"
            >
              <div class="pl__icon"><Icon :name="modeOf(p.params).icon" :size="32" /></div>
              <div class="pl__body">
                <h3 class="pl__name">{{ p.params.name }}</h3>
                <p class="pl__meta">
                  {{ modeOf(p.params).title }} · {{ timespanLabel(p.params.timespan_ms) }} ·
                  {{
                    p.active
                      ? `refreshes ${refreshLabel(p.params.refreshEvery).toLowerCase()}`
                      : 'auto-refresh off'
                  }}
                </p>
                <p class="pl__meta">Updated {{ formatRelative(p.last_update) }}</p>
              </div>
              <div class="pl__actions">
                <BaseButton :href="p.url" variant="inverse" icon="external">Open</BaseButton>
                <BaseButton
                  v-if="p.active"
                  variant="ghost"
                  icon="refresh"
                  class="pl__ghost"
                  :loading="refresh.isPending.value && refresh.variables.value === p.id"
                  @click="refresh.mutate(p.id)"
                  >Refresh</BaseButton
                >
                <BaseButton
                  v-if="p.active"
                  variant="ghost"
                  icon="stop"
                  class="pl__ghost"
                  @click="stop.mutate(p.id)"
                  >Stop auto-refresh</BaseButton
                >
              </div>
            </li>
          </ul>
        </QueryState>
      </section>
    </div>
  </div>
</template>

<style scoped>
.wizard-card {
  margin-bottom: var(--section);
}
.pl__h {
  margin: 8px 0 20px;
}
.pl {
  display: grid;
  gap: var(--gap);
}
.pl__card {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  gap: 20px;
  align-items: center;
  padding: 24px;
  border-radius: var(--radius-lg);
  background: var(--surface);
}
.pl__card--green {
  background: var(--field-green);
  color: var(--field-ink);
}
.pl__card--coral {
  background: var(--coral);
  color: var(--on-coral);
}
.pl__card--yellow {
  background: var(--yellow);
  color: var(--on-yellow);
}
.pl__card--lilac {
  background: var(--lilac);
  color: #160a2e;
}
.pl__card--pink {
  background: var(--pink);
  color: #2a0718;
}
.pl__card--ink {
  background: var(--surface-2);
}
.pl__icon {
  display: grid;
  place-items: center;
  width: 72px;
  height: 72px;
  border-radius: 20px;
  background: rgba(0, 0, 0, 0.14);
}
.pl__name {
  font-size: 1.5rem;
  margin-bottom: 6px;
  overflow-wrap: anywhere;
}
.pl__meta {
  font-weight: 600;
  opacity: 0.85;
}
.pl__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  justify-content: flex-end;
}
.pl__ghost {
  color: inherit;
  border-color: color-mix(in srgb, currentColor 40%, transparent);
}
@media (max-width: 760px) {
  .pl__card {
    grid-template-columns: auto minmax(0, 1fr);
  }
  .pl__actions {
    grid-column: 1 / -1;
    justify-content: flex-start;
  }
}
</style>
