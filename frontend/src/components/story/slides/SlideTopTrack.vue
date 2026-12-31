<script setup lang="ts">
import type { TopTrackSlide } from '@/api/types'
import Artwork from '@/components/ui/Artwork.vue'
import CountUp from '@/components/ui/CountUp.vue'
import { formatDate } from '@/utils/format'
defineProps<{ slide: TopTrackSlide }>()
</script>

<template>
  <div class="s-wrap">
    <p class="s-kicker s-rise">Your song of the period</p>
    <div class="s-art s-pop">
      <Artwork
        :src="slide.track.image_url"
        :alt="`${slide.track.album_name} cover`"
        eager
        radius="0"
      />
    </div>
    <h2 class="s-title s-rise" style="--i: 2">{{ slide.track.name }}</h2>
    <p class="s-kicker s-rise" style="--i: 3">{{ slide.track.artist_name }}</p>
    <p class="s-body s-rise" style="--i: 4">
      You played it <CountUp :value="slide.plays" /> times<template v-if="slide.first_played"
        >, ever since {{ formatDate(slide.first_played) }}</template
      >.
    </p>
  </div>
</template>
