<script setup lang="ts">
import { RouterLink } from 'vue-router'
import type { RankedArtist } from '@/api/types'
import Artwork from '@/components/ui/Artwork.vue'
import { formatDuration, formatPlays } from '@/utils/format'

withDefaults(defineProps<{ artists: RankedArtist[]; feature?: boolean }>(), { feature: true })
</script>

<template>
  <ol class="agrid" :class="{ 'agrid--feature': feature }">
    <li v-for="a in artists" :key="a.artist.id" class="agrid__item">
      <RouterLink :to="`/artist/${a.artist.id}`" class="agrid__link">
        <div class="agrid__art">
          <Artwork :src="a.artist.image_url" :alt="''" radius="var(--radius-lg)" />
          <span class="agrid__rank" aria-hidden="true">{{ a.rank }}</span>
        </div>
        <span class="agrid__name"
          ><span class="visually-hidden">Number {{ a.rank }}: </span>{{ a.artist.name }}</span
        >
        <span class="agrid__meta"
          >{{ formatDuration(a.minutes) }} · {{ formatPlays(a.plays) }}</span
        >
      </RouterLink>
    </li>
  </ol>
</template>

<style scoped>
.agrid {
  display: grid;
  gap: var(--gap);
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
}
.agrid--feature {
  grid-template-columns: repeat(6, minmax(0, 1fr));
}
.agrid--feature .agrid__item:first-child {
  grid-column: span 2;
  grid-row: span 2;
}
.agrid--feature .agrid__item:first-child .agrid__name {
  font-size: 1.75rem;
}
@media (max-width: 900px) {
  .agrid--feature {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@media (max-width: 560px) {
  .agrid--feature {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
.agrid__link {
  display: grid;
  gap: 6px;
  text-decoration: none;
  border-radius: var(--radius-lg);
}
.agrid__art {
  position: relative;
  transition: transform var(--dur) var(--ease-out);
}
.agrid__link:hover .agrid__art {
  transform: scale(1.03);
}
.agrid__rank {
  position: absolute;
  left: 12px;
  top: 12px;
  display: grid;
  place-items: center;
  min-width: 40px;
  height: 40px;
  padding: 0 8px;
  border-radius: var(--radius-pill);
  background: var(--bg);
  color: var(--text);
  font-weight: 800;
}
.agrid__name {
  margin-top: 6px;
  font-weight: 800;
  font-size: 1.125rem;
  line-height: 1.15;
  overflow-wrap: anywhere;
}
.agrid__meta {
  color: var(--text-2);
  font-size: 0.9375rem;
}
</style>
