<script setup lang="ts">
import { computed, toRef } from 'vue'
import { useCountUp } from '@/composables/useCountUp'
import { formatNumber } from '@/utils/format'

const props = withDefaults(
  defineProps<{
    value: number
    duration?: number
    delay?: number
    format?: (n: number) => string
  }>(),
  { duration: 1400, delay: 0, format: formatNumber },
)
const current = useCountUp(toRef(props, 'value'), { duration: props.duration, delay: props.delay })
const text = computed(() => props.format(current.value))
const final = computed(() => props.format(props.value))
</script>

<template>
  <!-- screen readers get the final value once; the animated digits are decorative -->
  <span class="count"
    ><span class="visually-hidden">{{ final }}</span
    ><span aria-hidden="true" data-testid="count-visible">{{ text }}</span></span
  >
</template>

<style scoped>
.count {
  font-variant-numeric: tabular-nums;
}
</style>
