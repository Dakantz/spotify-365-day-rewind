<script setup lang="ts">
import type { PeakDaySlide } from '@/api/types'
import Artwork from '@/components/ui/Artwork.vue'
import CountUp from '@/components/ui/CountUp.vue'
import { formatDate, formatWeekday } from '@/utils/format'
defineProps<{ slide: PeakDaySlide }>()
</script>

<template>
  <div class="s-wrap">
    <p class="s-kicker s-rise">Your biggest day</p>
    <h2 class="s-title s-rise" style="--i: 1">
      {{ formatWeekday(slide.date) }},<br />{{ formatDate(slide.date) }}
    </h2>
    <p class="s-mega s-rise" style="--i: 2"><CountUp :value="slide.minutes" /></p>
    <p class="s-body s-rise" style="--i: 3">
      minutes in a single day, over {{ slide.plays }} plays.
    </p>
    <div v-if="slide.top_track" class="s-row s-rise peak-track" style="--i: 4">
      <Artwork :src="slide.top_track.image_url" :size="64" radius="16px" eager />
      <span class="s-row__text"
        ><span class="s-row__name">{{ slide.top_track.name }}</span
        ><span class="s-row__meta">most played that day</span></span
      >
    </div>
  </div>
</template>

<style scoped>
.peak-track {
  grid-template-columns: 64px minmax(0, 1fr);
}
</style>
