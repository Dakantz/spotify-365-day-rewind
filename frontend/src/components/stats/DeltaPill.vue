<script setup lang="ts">
import { computed } from 'vue'
import { formatDelta } from '@/utils/format'

const props = defineProps<{ change: number | null }>()
const dir = computed(() =>
  props.change == null
    ? 'none'
    : props.change > 0.005
      ? 'up'
      : props.change < -0.005
        ? 'down'
        : 'flat',
)
</script>

<template>
  <span class="delta" :class="`delta--${dir}`">
    <svg
      v-if="dir === 'up' || dir === 'down'"
      width="14"
      height="14"
      viewBox="0 0 14 14"
      aria-hidden="true"
    >
      <path :d="dir === 'up' ? 'M7 2l5 7H2z' : 'M7 12l5-7H2z'" fill="currentColor" />
    </svg>
    {{ formatDelta(change) }}
    <span class="visually-hidden">compared with the previous period</span>
  </span>
</template>

<style scoped>
.delta {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: var(--radius-pill);
  font-weight: 700;
  font-size: 0.9375rem;
  background: rgba(0, 0, 0, 0.16);
}
</style>
