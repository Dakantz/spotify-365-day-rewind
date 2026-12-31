<script setup lang="ts">
import type { RankedAlbum } from '@/api/types'
import Artwork from '@/components/ui/Artwork.vue'
import { formatDuration } from '@/utils/format'

withDefaults(defineProps<{ albums: RankedAlbum[]; scroll?: boolean }>(), { scroll: true })
</script>

<template>
  <!-- horizontal scroller: focusable so keyboard users can scroll it -->
  <ol
    class="albums"
    :class="{ 'albums--scroll': scroll }"
    :tabindex="scroll ? 0 : undefined"
    :aria-label="scroll ? 'Top albums, scrollable' : undefined"
  >
    <li v-for="a in albums" :key="a.album.id" class="albums__item">
      <Artwork :src="a.album.image_url" :alt="''" />
      <span class="albums__name"
        ><span class="visually-hidden">Number {{ a.rank }}: </span>{{ a.album.name }}</span
      >
      <span class="albums__meta">{{ a.album.artist_name }}</span>
      <span class="albums__meta">{{ formatDuration(a.minutes) }}</span>
    </li>
  </ol>
</template>

<style scoped>
.albums {
  position: relative;
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: minmax(170px, 1fr);
  gap: var(--gap);
  overflow-x: auto;
  padding-bottom: 8px;
  scroll-snap-type: x mandatory;
}
/* fade at the right edge hints that there is more to scroll */
.albums--scroll {
  mask-image: linear-gradient(to right, #000 calc(100% - 48px), transparent);
  padding-right: 48px;
}
.albums__item {
  display: grid;
  gap: 4px;
  scroll-snap-align: start;
  min-width: 0;
}
.albums__name {
  margin-top: 8px;
  font-weight: 800;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.albums__meta {
  color: var(--text-2);
  font-size: 0.9375rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
