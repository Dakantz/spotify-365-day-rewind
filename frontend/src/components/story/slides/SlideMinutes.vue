<script setup lang="ts">
import { computed } from 'vue'
import type { MinutesSlide } from '@/api/types'
import CountUp from '@/components/ui/CountUp.vue'
import { formatDelta, formatNumber, relativeChange } from '@/utils/format'

const props = defineProps<{ slide: MinutesSlide }>()
const change = computed(() => relativeChange(props.slide.minutes, props.slide.previous_minutes))
</script>

<template>
  <div class="s-wrap">
    <p class="s-kicker s-rise">You spent</p>
    <p class="s-mega s-rise" style="--i: 1"><CountUp :value="slide.minutes" :duration="1800" /></p>
    <p class="s-title s-rise" style="--i: 2">minutes listening</p>
    <p class="s-body s-rise" style="--i: 3">
      That is {{ slide.days_equivalent.toFixed(1) }} days of nonstop sound, across
      {{ formatNumber(slide.plays) }} plays.
    </p>
    <p v-if="change != null" class="s-chip s-rise" style="--i: 4">
      {{ formatDelta(change) }} on the period before
    </p>
  </div>
</template>
