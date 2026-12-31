<script setup lang="ts">
/** Big semicircular dial for the taste match percentage. */
import { computed, toRef } from 'vue'
import { useCountUp } from '@/composables/useCountUp'

const props = withDefaults(defineProps<{ value: number; size?: number }>(), { size: 320 })
const shown = useCountUp(toRef(props, 'value'), { duration: 1200 })
const clamped = computed(() => Math.min(100, Math.max(0, shown.value)))
// semicircle length for r = 80 → π·80
const LEN = Math.PI * 80
const dash = computed(() => `${(clamped.value / 100) * LEN} ${LEN}`)
</script>

<template>
  <div
    class="dial"
    :style="{ width: `${size}px` }"
    role="meter"
    aria-valuemin="0"
    aria-valuemax="100"
    :aria-valuenow="value"
    :aria-label="`Taste match ${value}%`"
  >
    <svg viewBox="0 0 200 116" aria-hidden="true">
      <path d="M20 100 A80 80 0 0 1 180 100" class="dial__track" />
      <path d="M20 100 A80 80 0 0 1 180 100" class="dial__value" :stroke-dasharray="dash" />
    </svg>
    <div class="dial__text">
      <span class="dial__num">{{ Math.round(clamped) }}<span class="dial__pct">%</span></span>
      <span class="dial__label">taste match</span>
    </div>
  </div>
</template>

<style scoped>
.dial {
  position: relative;
  max-width: 100%;
}
svg {
  width: 100%;
  height: auto;
  overflow: visible;
}
.dial__track,
.dial__value {
  fill: none;
  stroke-width: 22;
  stroke-linecap: round;
}
.dial__track {
  stroke: var(--surface-3);
}
.dial__value {
  stroke: var(--accent);
}
.dial__text {
  position: absolute;
  inset: auto 0 0 0;
  display: grid;
  justify-items: center;
}
.dial__num {
  font-size: clamp(3rem, 2rem + 4vw, 4.5rem);
  font-weight: 800;
  line-height: 1;
  letter-spacing: -0.04em;
  font-variant-numeric: tabular-nums;
}
.dial__pct {
  font-size: 0.5em;
}
.dial__label {
  color: var(--text-2);
  font-weight: 600;
}
</style>
