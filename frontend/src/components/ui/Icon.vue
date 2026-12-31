<script setup lang="ts">
import { ICONS, type IconName } from './icons'

withDefaults(defineProps<{ name: IconName; size?: number; label?: string }>(), {
  size: 24,
  label: undefined,
})
</script>

<template>
  <svg
    class="icon"
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="2"
    stroke-linecap="round"
    stroke-linejoin="round"
    :role="label ? 'img' : undefined"
    :aria-label="label"
    :aria-hidden="label ? undefined : 'true'"
    focusable="false"
  >
    <path
      :d="ICONS[name]"
      :fill="name === 'play' || name === 'pause' || name === 'stop' ? 'currentColor' : 'none'"
    />
  </svg>
</template>

<style scoped>
.icon {
  flex: none;
}
</style>
