<script setup lang="ts">
/** Vertical bars (e.g. minutes by hour or weekday) built from HTML for crisp text. */
import { computed, ref } from 'vue'
import { maxOf } from '@/utils/chart'
import { formatDuration } from '@/utils/format'

const props = withDefaults(
  defineProps<{
    values: readonly number[]
    labels: readonly string[]
    /** show every n-th label */
    labelEvery?: number
    highlight?: number | null
    height?: number
    label: string
    format?: (v: number) => string
  }>(),
  { labelEvery: 1, highlight: null, height: 180, format: formatDuration },
)

const max = computed(() => maxOf(props.values) || 1)
const active = ref<number | null>(null)
</script>

<template>
  <figure class="bars" :aria-label="label" role="group">
    <div class="bars__plot" :style="{ height: `${height}px` }">
      <div
        v-for="(v, i) in values"
        :key="i"
        class="bars__col"
        tabindex="0"
        :aria-label="`${labels[i]}: ${format(v)}`"
        @pointerenter="active = i"
        @pointerleave="active = null"
        @focus="active = i"
        @blur="active = null"
      >
        <span
          class="bars__bar"
          :class="{ 'is-hi': i === highlight, 'is-active': i === active }"
          :style="{ height: `${Math.max(v > 0 ? 3 : 0, (v / max) * 100)}%` }"
        />
        <span v-if="active === i" class="bars__tip" role="presentation"
          >{{ labels[i] }} · {{ format(v) }}</span
        >
      </div>
    </div>
    <div class="bars__labels" aria-hidden="true">
      <span v-for="(l, i) in labels" :key="i">{{ i % labelEvery === 0 ? l : '' }}</span>
    </div>
  </figure>
</template>

<style scoped>
.bars__plot {
  display: flex;
  align-items: flex-end;
  gap: 2px;
  border-bottom: 1px solid var(--line-strong);
}
.bars__col {
  position: relative;
  flex: 1;
  height: 100%;
  display: flex;
  align-items: flex-end;
  min-width: 0;
  outline-offset: 2px;
}
.bars__bar {
  width: 100%;
  background: var(--seq-3);
  border-radius: 4px 4px 0 0;
  transition: background-color var(--dur);
}
.bars__bar.is-hi {
  background: var(--accent);
}
.bars__bar.is-active {
  background: var(--yellow);
}
.bars__tip {
  position: absolute;
  bottom: calc(100% + 6px);
  left: 50%;
  transform: translateX(-50%);
  z-index: 3;
  padding: 6px 10px;
  border-radius: 10px;
  background: var(--text);
  color: var(--bg);
  font-size: 0.8125rem;
  font-weight: 600;
  white-space: nowrap;
  pointer-events: none;
}
.bars__labels {
  display: flex;
  gap: 2px;
  margin-top: 8px;
}
.bars__labels span {
  flex: 1;
  min-width: 0;
  font-size: 0.8125rem;
  color: var(--text-3);
  text-align: center;
  overflow: visible;
  white-space: nowrap;
}
</style>
