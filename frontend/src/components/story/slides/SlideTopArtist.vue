<script setup lang="ts">
import type { TopArtistSlide } from '@/api/types'
import Artwork from '@/components/ui/Artwork.vue'
import CountUp from '@/components/ui/CountUp.vue'
import { formatPercent } from '@/utils/format'
defineProps<{ slide: TopArtistSlide }>()
</script>

<template>
  <div class="s-wrap">
    <p class="s-kicker s-rise">Your top artist</p>
    <div class="s-art s-pop">
      <Artwork :src="slide.artist.image_url" :alt="slide.artist.name" eager radius="0" />
    </div>
    <h2 class="s-title s-rise" style="--i: 2">{{ slide.artist.name }}</h2>
    <p class="s-body s-rise" style="--i: 3">
      <CountUp :value="slide.minutes" /> minutes together — {{ formatPercent(slide.share) }} of
      everything you played.
    </p>
  </div>
</template>
