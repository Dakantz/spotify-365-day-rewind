<script setup lang="ts">
import type { TopTracksSlide } from '@/api/types'
import Artwork from '@/components/ui/Artwork.vue'
defineProps<{ slide: TopTracksSlide }>()
</script>

<template>
  <div class="s-wrap">
    <h2 class="s-title s-rise">Your top songs</h2>
    <ol class="s-list">
      <li
        v-for="(t, i) in slide.tracks"
        :key="t.track.id"
        class="s-row s-rise"
        :style="{ '--i': i + 1 }"
      >
        <span class="s-row__rank">{{ t.rank }}</span>
        <Artwork :src="t.track.image_url" :size="64" radius="16px" eager />
        <span class="s-row__text"
          ><span class="s-row__name">{{ t.track.name }}</span
          ><span class="s-row__meta">{{ t.track.artist_name }} · {{ t.plays }} plays</span></span
        >
      </li>
    </ol>
  </div>
</template>
