<script setup lang="ts">
import { computed } from 'vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import { usePeriod } from '@/composables/usePeriod'
import { toIsoDate } from '@/utils/format'
import { PERIOD_OPTIONS, type PeriodKey } from '@/utils/period'

const { key, customFrom, customTo, description } = usePeriod()
const options = PERIOD_OPTIONS.map((o) => ({ value: o.key as PeriodKey, label: o.label }))
const today = computed(() => toIsoDate(new Date()))
</script>

<template>
  <div class="period">
    <SegmentedControl
      v-model="key"
      :options="options"
      label="Time period"
      data-testid="period-switcher"
    />
    <div v-if="key === 'custom'" class="period__custom">
      <label>
        <span>From</span>
        <input v-model="customFrom" type="date" lang="en-GB" :max="customTo" />
      </label>
      <label>
        <span>To</span>
        <input v-model="customTo" type="date" lang="en-GB" :min="customFrom" :max="today" />
      </label>
    </div>
    <p class="period__desc" aria-live="polite">{{ description }}</p>
  </div>
</template>

<style scoped>
.period {
  display: grid;
  gap: 12px;
  justify-items: start;
}
.period__custom {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}
.period__custom label {
  display: grid;
  gap: 4px;
  font-weight: 600;
  font-size: 0.9375rem;
  color: var(--text-2);
}
.period__custom input {
  min-height: 52px;
  padding: 0 18px;
  border: 2px solid var(--line-strong);
  border-radius: var(--radius-pill);
  background: var(--surface);
  color: var(--text);
  font-weight: 600;
}
.period__custom input:focus-visible {
  outline: none;
  border-color: var(--accent);
}
.period__desc {
  color: var(--text-2);
  font-size: 0.9375rem;
  padding-left: 8px;
}
</style>
