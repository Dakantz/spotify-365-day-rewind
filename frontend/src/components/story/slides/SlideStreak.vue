<script setup lang="ts">
import { computed } from 'vue'
import type { StreakSlide } from '@/api/types'
import CountUp from '@/components/ui/CountUp.vue'
import { formatShortDate } from '@/utils/format'
import { useStoryScope } from '../context'
const props = defineProps<{ slide: StreakSlide }>()
const scope = useStoryScope()
const dots = computed(() => Math.min(60, props.slide.total_days))
const activeDots = computed(() =>
  Math.round((props.slide.active_days / Math.max(1, props.slide.total_days)) * dots.value),
)
</script>

<template>
  <div class="s-wrap">
    <p class="s-kicker s-rise">Longest streak</p>
    <p class="s-mega s-rise" style="--i: 1"><CountUp :value="slide.longest.length" /></p>
    <h2 class="s-title s-rise" style="--i: 2">
      {{ slide.longest.length === 1 ? 'day' : 'days in a row' }}
    </h2>
    <p class="s-body s-rise" style="--i: 3">
      From {{ formatShortDate(slide.longest.start) }} to {{ formatShortDate(slide.longest.end) }}.
      Music on {{ slide.active_days }} of {{ slide.total_days }} days {{ scope.phrase }}.
    </p>
    <div class="dots s-rise" style="--i: 4" aria-hidden="true">
      <span v-for="i in dots" :key="i" :class="{ on: i <= activeDots }" />
    </div>
  </div>
</template>

<style scoped>
.dots {
  display: grid;
  grid-template-columns: repeat(15, 1fr);
  gap: 6px;
  max-width: 360px;
}
.dots span {
  aspect-ratio: 1;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.16);
}
.dots span.on {
  background: currentColor;
}
</style>
