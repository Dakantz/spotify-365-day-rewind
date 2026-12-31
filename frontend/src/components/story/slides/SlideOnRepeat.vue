<script setup lang="ts">
import type { OnRepeatSlide } from '@/api/types'
import Artwork from '@/components/ui/Artwork.vue'
import CountUp from '@/components/ui/CountUp.vue'
import { formatDate } from '@/utils/format'
defineProps<{ slide: OnRepeatSlide }>()
</script>

<template>
  <div class="s-wrap">
    <p class="s-kicker s-rise">On repeat</p>
    <div class="s-art s-pop repeat-art">
      <Artwork
        :src="slide.track.image_url"
        :alt="`${slide.track.album_name} cover`"
        eager
        radius="0"
      />
    </div>
    <h2 class="s-title s-rise" style="--i: 2">
      <CountUp :value="slide.plays" /> {{ slide.plays === 1 ? 'time' : 'times' }} in one day
    </h2>
    <p class="s-body s-rise" style="--i: 3">
      On {{ formatDate(slide.date) }} you could not stop playing “{{ slide.track.name }}” by
      {{ slide.track.artist_name }}.
    </p>
  </div>
</template>

<style scoped>
.story .repeat-art {
  width: min(48vw, 220px, 30vh);
}
</style>
