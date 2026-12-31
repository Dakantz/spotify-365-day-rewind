<script setup lang="ts">
/** Horizontal labelled bars (genres, shares). Values are relative to the max row. */
import { computed } from 'vue'
import { maxOf } from '@/utils/chart'

export interface BarListItem {
  key: string
  label: string
  value: number
  display: string
  to?: string
}

const props = withDefaults(
  defineProps<{ items: BarListItem[]; tone?: 'accent' | 'coral' | 'yellow' | 'lilac' }>(),
  {
    tone: 'accent',
  },
)
const max = computed(() => maxOf(props.items.map((i) => i.value)) || 1)
</script>

<template>
  <ol class="barlist" :class="`barlist--${tone}`">
    <li v-for="item in items" :key="item.key" class="barlist__row">
      <div class="barlist__head">
        <span class="barlist__label">{{ item.label }}</span>
        <span class="barlist__value">{{ item.display }}</span>
      </div>
      <div class="barlist__track" aria-hidden="true">
        <span
          class="barlist__fill"
          :style="{ width: `${Math.max(2, (item.value / max) * 100)}%` }"
        />
      </div>
    </li>
  </ol>
</template>

<style scoped>
.barlist {
  display: grid;
  gap: 16px;
}
.barlist__head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}
.barlist__label {
  font-weight: 700;
  text-transform: capitalize;
}
.barlist__value {
  color: var(--text-2);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.barlist__track {
  height: 14px;
  border-radius: var(--radius-pill);
  background: var(--surface-2);
  overflow: hidden;
}
.barlist__fill {
  display: block;
  height: 100%;
  border-radius: var(--radius-pill);
  background: var(--accent);
  transform-origin: left;
  animation: grow 700ms var(--ease-out) both;
}
.barlist--coral .barlist__fill {
  background: var(--coral);
}
.barlist--yellow .barlist__fill {
  background: var(--yellow);
}
.barlist--lilac .barlist__fill {
  background: var(--lilac);
}
@keyframes grow {
  from {
    transform: scaleX(0);
  }
}
</style>
