<script setup lang="ts">
import { RouterLink } from 'vue-router'
import type { RankedTrack } from '@/api/types'
import Artwork from '@/components/ui/Artwork.vue'
import { formatDuration, formatPlays } from '@/utils/format'

withDefaults(defineProps<{ tracks: RankedTrack[]; showArtist?: boolean }>(), { showArtist: true })
</script>

<template>
  <ol class="tlist">
    <li v-for="t in tracks" :key="t.track.id" class="tlist__row">
      <span class="tlist__rank" aria-hidden="true">{{ t.rank }}</span>
      <Artwork :src="t.track.image_url" :size="56" radius="12px" />
      <div class="tlist__text">
        <span class="tlist__name">
          <span class="visually-hidden">Number {{ t.rank }}: </span>{{ t.track.name }}
          <span
            v-if="t.track.explicit"
            class="tlist__explicit"
            title="Explicit"
            aria-label="Explicit"
            >E</span
          >
        </span>
        <RouterLink v-if="showArtist" :to="`/artist/${t.track.artist_id}`" class="tlist__artist">{{
          t.track.artist_name
        }}</RouterLink>
        <span v-else class="tlist__artist">{{ t.track.album_name }}</span>
      </div>
      <!-- lists are ranked by listening time, so time is the primary figure -->
      <div class="tlist__nums">
        <span class="tlist__mins" data-testid="track-minutes">{{ formatDuration(t.minutes) }}</span>
        <span class="tlist__plays">{{ formatPlays(t.plays) }}</span>
      </div>
    </li>
  </ol>
</template>

<style scoped>
.tlist {
  display: grid;
  gap: 4px;
}
.tlist__row {
  display: grid;
  grid-template-columns: 32px 56px minmax(0, 1fr) auto;
  align-items: center;
  gap: 14px;
  min-height: 72px;
  padding: 8px 14px 8px 8px;
  border-radius: var(--radius);
  transition: background-color var(--dur);
}
.tlist__row:hover {
  background: var(--surface);
}
.tlist__rank {
  text-align: center;
  font-weight: 800;
  font-size: 1.125rem;
  color: var(--text-2);
  font-variant-numeric: tabular-nums;
}
.tlist__text {
  display: grid;
  min-width: 0;
}
.tlist__name {
  font-weight: 700;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.tlist__explicit {
  display: inline-grid;
  place-items: center;
  width: 18px;
  height: 18px;
  margin-left: 6px;
  border-radius: 4px;
  background: var(--text-3);
  color: var(--bg);
  font-size: 0.8125rem;
  font-weight: 800;
  vertical-align: 2px;
}
.tlist__artist {
  color: var(--text-2);
  text-decoration: none;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  width: fit-content;
  max-width: 100%;
  min-height: 24px;
}
a.tlist__artist {
  position: relative;
}
/* extend the tap target to 44 px without changing the layout */
a.tlist__artist::after {
  content: '';
  position: absolute;
  inset: -10px 0;
}
a.tlist__artist:hover {
  color: var(--text);
  text-decoration: underline;
}
.tlist__nums {
  display: grid;
  justify-items: end;
  font-variant-numeric: tabular-nums;
}
.tlist__mins {
  font-weight: 700;
  white-space: nowrap;
}
.tlist__plays {
  color: var(--text-2);
  font-size: 0.9375rem;
  white-space: nowrap;
}
@media (max-width: 480px) {
  .tlist__row {
    grid-template-columns: 24px 48px minmax(0, 1fr) auto;
    gap: 10px;
  }
  .tlist__row :deep(.art) {
    width: 48px !important;
  }
  .tlist__plays {
    display: none;
  }
}
</style>
