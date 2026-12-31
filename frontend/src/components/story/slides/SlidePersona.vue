<script setup lang="ts">
import { computed } from 'vue'
import type { PersonaSlide } from '@/api/types'
import RadialClock from '@/components/charts/RadialClock.vue'
import { formatHour } from '@/utils/format'
import { PERSONAS } from '@/utils/persona'
const props = defineProps<{ slide: PersonaSlide }>()
const info = computed(() => PERSONAS[props.slide.persona])
</script>

<template>
  <div class="s-wrap">
    <p class="s-kicker s-rise">Your listening persona</p>
    <h2 class="s-title s-rise" style="--i: 1">{{ info.title }}</h2>
    <div class="s-pop clock-wrap">
      <RadialClock :values="slide.by_hour" :peak="slide.peak_hour" :size="240" tone="ink" />
    </div>
    <p class="s-body s-rise" style="--i: 3">
      {{ info.blurb }} Peak hour: {{ formatHour(slide.peak_hour) }}.
    </p>
  </div>
</template>

<style scoped>
.clock-wrap {
  width: fit-content;
}
</style>
