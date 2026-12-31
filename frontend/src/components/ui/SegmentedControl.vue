<script setup lang="ts" generic="T extends string | number">
import { ref } from 'vue'

const props = withDefaults(
  defineProps<{
    options: readonly { value: T; label: string }[]
    label: string
    size?: 'md' | 'lg'
  }>(),
  { size: 'lg' },
)
const model = defineModel<T>({ required: true })
const buttons = ref<HTMLButtonElement[]>([])

function onKey(e: KeyboardEvent, i: number) {
  const delta =
    e.key === 'ArrowRight' || e.key === 'ArrowDown'
      ? 1
      : e.key === 'ArrowLeft' || e.key === 'ArrowUp'
        ? -1
        : 0
  let target = -1
  if (delta) target = (i + delta + props.options.length) % props.options.length
  if (e.key === 'Home') target = 0
  if (e.key === 'End') target = props.options.length - 1
  if (target < 0) return
  e.preventDefault()
  const opt = props.options[target]
  if (opt) model.value = opt.value
  buttons.value[target]?.focus()
}
</script>

<template>
  <div class="seg" :class="`seg--${size}`" role="radiogroup" :aria-label="label">
    <button
      v-for="(opt, i) in options"
      :key="String(opt.value)"
      ref="buttons"
      type="button"
      role="radio"
      class="seg__item"
      :aria-checked="model === opt.value"
      :tabindex="model === opt.value ? 0 : -1"
      @click="model = opt.value"
      @keydown="onKey($event, i)"
    >
      {{ opt.label }}
    </button>
  </div>
</template>

<style scoped>
.seg {
  position: relative;
  display: flex;
  gap: 4px;
  padding: 5px;
  background: var(--surface);
  border-radius: var(--radius-pill);
  max-width: 100%;
  overflow-x: auto;
  scrollbar-width: none;
}
.seg::-webkit-scrollbar {
  display: none;
}
.seg__item {
  flex: 1 0 auto;
  min-height: var(--tap);
  padding: 0 18px;
  border: 0;
  border-radius: var(--radius-pill);
  background: transparent;
  color: var(--text-2);
  font-weight: 700;
  font-size: 1rem;
  white-space: nowrap;
  transition:
    background-color var(--dur),
    color var(--dur);
}
.seg--lg .seg__item {
  min-height: 52px;
  padding: 0 24px;
  font-size: 1.0625rem;
}
.seg__item:hover {
  color: var(--text);
}
.seg__item[aria-checked='true'] {
  background: var(--accent);
  color: var(--on-accent);
}
.seg__item:focus-visible {
  outline-offset: -3px;
  border-radius: var(--radius-pill);
}
@media (max-width: 560px) {
  .seg--lg .seg__item {
    padding: 0 16px;
    font-size: 1rem;
  }
}
</style>
