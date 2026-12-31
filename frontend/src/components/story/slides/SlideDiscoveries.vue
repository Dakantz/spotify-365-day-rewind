<script setup lang="ts">
import type { DiscoveriesSlide } from '@/api/types'
import Artwork from '@/components/ui/Artwork.vue'
import CountUp from '@/components/ui/CountUp.vue'
defineProps<{ slide: DiscoveriesSlide }>()
</script>

<template>
  <div class="s-wrap">
    <p class="s-kicker s-rise">Fresh finds</p>
    <p class="s-mega s-rise" style="--i: 1"><CountUp :value="slide.count" /></p>
    <h2 class="s-title s-rise" style="--i: 2">
      {{ slide.count === 1 ? 'new artist entered your life' : 'new artists entered your life' }}
    </h2>
    <ul class="disc">
      <li
        v-for="(a, i) in slide.highlight"
        :key="a.id"
        class="disc__item s-rise"
        :style="{ '--i': i + 3 }"
      >
        <Artwork :src="a.image_url" :size="72" round eager />
        <span>{{ a.name }}</span>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.disc {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
}
.disc__item {
  display: grid;
  justify-items: center;
  gap: 6px;
  width: 96px;
  text-align: center;
  font-weight: 700;
  font-size: 0.9375rem;
  line-height: 1.2;
}
</style>
