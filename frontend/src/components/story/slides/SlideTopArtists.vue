<script setup lang="ts">
import type { TopArtistsSlide } from '@/api/types'
import Artwork from '@/components/ui/Artwork.vue'
import { formatNumber } from '@/utils/format'
defineProps<{ slide: TopArtistsSlide }>()
</script>

<template>
  <div class="s-wrap">
    <h2 class="s-title s-rise">Your top artists</h2>
    <ol class="s-list">
      <li
        v-for="(a, i) in slide.artists"
        :key="a.artist.id"
        class="s-row s-rise"
        :style="{ '--i': i + 1 }"
      >
        <span class="s-row__rank">{{ a.rank }}</span>
        <Artwork :src="a.artist.image_url" :size="64" radius="16px" eager />
        <span class="s-row__text"
          ><span class="s-row__name">{{ a.artist.name }}</span
          ><span class="s-row__meta">{{ formatNumber(a.minutes) }} minutes</span></span
        >
      </li>
    </ol>
  </div>
</template>
