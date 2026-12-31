<script setup lang="ts">
import Icon from '@/components/ui/Icon.vue'
import type { IconName } from '@/components/ui/icons'

defineProps<{
  title: string
  text?: string
  icon?: IconName
  selected: boolean
  tone?: string
  multi?: boolean
}>()
defineEmits<{ select: [] }>()
</script>

<template>
  <button
    type="button"
    class="opt"
    :class="[`opt--${tone ?? 'plain'}`, { 'is-selected': selected }]"
    :role="multi ? 'checkbox' : 'radio'"
    :aria-checked="selected"
    @click="$emit('select')"
  >
    <span v-if="icon" class="opt__icon"><Icon :name="icon" :size="28" /></span>
    <span class="opt__title">{{ title }}</span>
    <span v-if="text" class="opt__text">{{ text }}</span>
    <span class="opt__check" aria-hidden="true"><Icon name="check" :size="18" /></span>
  </button>
</template>

<style scoped>
.opt {
  position: relative;
  display: grid;
  align-content: start;
  justify-items: start;
  gap: 8px;
  min-height: 150px;
  padding: 22px;
  border: 3px solid transparent;
  border-radius: var(--radius-lg);
  background: var(--surface);
  color: var(--text);
  text-align: left;
  transition:
    transform var(--dur) var(--ease-out),
    border-color var(--dur);
}
.opt:hover {
  transform: translateY(-2px);
}
/* strong selected state: thick ring with offset, a lift, and the others dimmed */
.opt.is-selected {
  border-color: var(--text);
  box-shadow:
    0 0 0 4px var(--bg),
    0 0 0 8px var(--text);
  transform: translateY(-2px) scale(1.02);
}

.opt:focus-visible {
  border-radius: var(--radius-lg);
}
.opt__icon {
  display: grid;
  place-items: center;
  width: 52px;
  height: 52px;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.12);
  margin-bottom: 8px;
}
.opt__title {
  font-weight: 800;
  font-size: 1.25rem;
  line-height: 1.1;
}
.opt__text {
  font-weight: 600;
  opacity: 0.85;
}
.opt__check {
  position: absolute;
  top: 16px;
  right: 16px;
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: var(--text);
  color: var(--bg);
  opacity: 0;
  transform: scale(0.6);
  transition:
    opacity var(--dur),
    transform var(--dur) var(--ease-spring);
}
.opt.is-selected .opt__check {
  opacity: 1;
  transform: none;
}
.opt--green {
  background: var(--field-green);
  color: var(--field-ink);
}
.opt--coral {
  background: var(--coral);
  color: var(--on-coral);
}
.opt--yellow {
  background: var(--yellow);
  color: var(--on-yellow);
}
.opt--lilac {
  background: var(--lilac);
  color: #160a2e;
}
.opt--pink {
  background: var(--pink);
  color: #2a0718;
}
.opt--ink {
  background: linear-gradient(135deg, #2b6cff 0%, #7b4be0 100%);
  color: #ffffff;
}
.opt--green.is-selected,
.opt--coral.is-selected,
.opt--yellow.is-selected,
.opt--lilac.is-selected,
.opt--pink.is-selected {
  border-color: var(--ink);
}
.opt--ink.is-selected {
  border-color: var(--ink);
}
.opt--green .opt__check,
.opt--coral .opt__check,
.opt--yellow .opt__check,
.opt--lilac .opt__check,
.opt--pink .opt__check {
  background: var(--ink);
  color: #fff;
}
.opt--ink .opt__check {
  background: #ffffff;
  color: #2b2a6b;
}
</style>
