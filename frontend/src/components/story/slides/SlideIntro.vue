<script setup lang="ts">
import type { IntroSlide } from '@/api/types'
import { firstName } from '@/utils/format'
defineProps<{ slide: IntroSlide }>()
</script>

<template>
  <div class="s-wrap">
    <p class="s-kicker s-rise">Hey {{ firstName(slide.user_name) }},</p>
    <h2 class="s-title s-rise" style="--i: 1">{{ slide.title }}</h2>
    <p class="s-body s-rise" style="--i: 2">
      Press play on the highlights. Tap to skip, hold to pause.
    </p>
  </div>
</template>
