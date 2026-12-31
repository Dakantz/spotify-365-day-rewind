<script setup lang="ts">
import type { TopTrackSlide } from '@/api/types'
import Artwork from '@/components/ui/Artwork.vue'
import CountUp from '@/components/ui/CountUp.vue'
import { formatDate, formatPlays } from '@/utils/format'
import { useStoryScope } from '../context'
defineProps<{ slide: TopTrackSlide }>()
const scope = useStoryScope()
</script>

<template>
  <div class="s-wrap">
    <p class="s-kicker s-rise">Your song of {{ scope.noun }}</p>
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
      <CountUp :value="slide.plays" :format="formatPlays" /> {{ scope.phrase }}.<template
        v-if="slide.first_played"
      >
        First played {{ formatDate(slide.first_played) }}.</template
      >
    </p>
  </div>
</template>
