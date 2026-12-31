<script setup lang="ts">
import CountUp from '@/components/ui/CountUp.vue'
import { formatNumber } from '@/utils/format'

withDefaults(
  defineProps<{
    label: string
    value: number
    format?: (n: number) => string
    note?: string
    tone?: 'plain' | 'green' | 'coral' | 'yellow' | 'lilac'
    large?: boolean
  }>(),
  { format: formatNumber, note: undefined, tone: 'plain', large: false },
)
</script>

<template>
  <div class="stat" :class="[`stat--${tone}`, { 'stat--large': large }]">
    <dt class="stat__label">{{ label }}</dt>
    <dd class="stat__value figure"><CountUp :value="value" :format="format" :duration="900" /></dd>
    <dd v-if="note || $slots.note" class="stat__note">
      <slot name="note">{{ note }}</slot>
    </dd>
  </div>
</template>

<style scoped>
.stat {
  display: grid;
  align-content: start;
  gap: 10px;
  padding: 24px;
  border-radius: var(--radius-lg);
  background: var(--surface);
  min-width: 0;
}
.stat__label {
  font-weight: 700;
  color: var(--text-2);
}
.stat__value {
  margin: 0;
  overflow-wrap: anywhere;
}
.stat--large .stat__value {
  font-size: clamp(3rem, 2rem + 4vw, 5rem);
}
.stat__note {
  margin: 0;
  color: var(--text-2);
  font-size: 0.9375rem;
}
.stat--green {
  background: var(--field-green);
  color: var(--field-ink);
}
.stat--coral {
  background: var(--coral);
  color: var(--on-coral);
}
.stat--yellow {
  background: var(--yellow);
  color: var(--on-yellow);
}
.stat--lilac {
  background: var(--lilac);
  color: #1b0f33;
}
.stat--green .stat__label,
.stat--green .stat__note,
.stat--coral .stat__label,
.stat--coral .stat__note,
.stat--yellow .stat__label,
.stat--yellow .stat__note,
.stat--lilac .stat__label,
.stat--lilac .stat__note {
  color: inherit;
  opacity: 0.86;
}
</style>
