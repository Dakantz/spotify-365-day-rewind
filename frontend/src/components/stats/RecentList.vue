<script setup lang="ts">
import { RouterLink } from 'vue-router'
import type { RecentPlay } from '@/api/types'
import Artwork from '@/components/ui/Artwork.vue'
import { formatRelative } from '@/utils/format'

defineProps<{ plays: RecentPlay[] }>()
</script>

<template>
  <ul class="recent">
    <li v-for="p in plays" :key="p.played_at + p.track.id" class="recent__row">
      <Artwork :src="p.track.image_url" :size="52" radius="12px" />
      <div class="recent__text">
        <span class="recent__name">{{ p.track.name }}</span>
        <RouterLink :to="`/artist/${p.track.artist_id}`" class="recent__artist">{{
          p.track.artist_name
        }}</RouterLink>
      </div>
      <time class="recent__time" :datetime="p.played_at">{{ formatRelative(p.played_at) }}</time>
    </li>
  </ul>
</template>

<style scoped>
.recent {
  display: grid;
  gap: 4px;
}
.recent__row {
  display: grid;
  grid-template-columns: 52px minmax(0, 1fr) auto;
  gap: 14px;
  align-items: center;
  min-height: 64px;
  padding: 6px 8px;
  border-radius: var(--radius);
}
.recent__row:hover {
  background: var(--surface);
}
.recent__text {
  display: grid;
  min-width: 0;
}
.recent__name {
  font-weight: 700;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.recent__artist {
  color: var(--text-2);
  text-decoration: none;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  width: fit-content;
  max-width: 100%;
}
.recent__artist {
  position: relative;
}
.recent__artist::after {
  content: '';
  position: absolute;
  inset: -10px 0;
}
.recent__artist:hover {
  text-decoration: underline;
}
.recent__time {
  color: var(--text-2);
  font-size: 0.9375rem;
  white-space: nowrap;
}
</style>
