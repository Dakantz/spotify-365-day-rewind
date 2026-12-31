<script setup lang="ts">
import { computed } from 'vue'
import type { GenreSlide } from '@/api/types'
import { formatPercent } from '@/utils/format'
const props = defineProps<{ slide: GenreSlide }>()
const max = computed(() => Math.max(...props.slide.genres.map((g) => g.share), 0.01))
</script>

<template>
  <div class="s-wrap">
    <p class="s-kicker s-rise">Your sound was mostly</p>
    <h2 class="s-title s-rise genre-top" style="--i: 1">{{ slide.genres[0]?.genre ?? '—' }}</h2>
    <ol class="genres">
      <li
        v-for="(g, i) in slide.genres"
        :key="g.genre"
        class="genres__row s-rise"
        :style="{ '--i': i + 2 }"
      >
        <span class="genres__name">{{ g.genre }}</span>
        <span class="genres__bar"
          ><span :style="{ width: `${(g.share / max) * 100}%`, '--i': i }"
        /></span>
        <span class="genres__pct">{{ formatPercent(g.share) }}</span>
      </li>
    </ol>
  </div>
</template>

<style scoped>
.genre-top {
  text-transform: capitalize;
}
.genres {
  display: grid;
  gap: 14px;
}
.genres__row {
  display: grid;
  grid-template-columns: minmax(0, 9rem) 1fr 3.5rem;
  gap: 12px;
  align-items: center;
  font-weight: 700;
}
.genres__name {
  text-transform: capitalize;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.genres__bar {
  height: 18px;
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.14);
  overflow: hidden;
}
.genres__bar span {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: currentColor;
  transform-origin: left;
  animation: grow-x 900ms var(--ease-out) both;
  animation-delay: calc(var(--i) * 110ms + 300ms);
}
.genres__pct {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
@keyframes grow-x {
  from {
    transform: scaleX(0);
  }
}
</style>
