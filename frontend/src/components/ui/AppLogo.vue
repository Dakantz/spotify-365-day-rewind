<script setup lang="ts">
withDefaults(defineProps<{ size?: number; withText?: boolean }>(), { size: 36, withText: true })
</script>

<template>
  <span class="logo">
    <svg :width="size" :height="size" viewBox="0 0 40 40" aria-hidden="true" focusable="false">
      <circle cx="20" cy="20" r="20" fill="var(--accent)" />
      <path
        d="M9 24c3-2 5-2 8 0s5 2 8 0 5-2 6-1"
        stroke="var(--on-accent)"
        stroke-width="3"
        fill="none"
        stroke-linecap="round"
      />
      <path
        d="M9 17c3-2 5-2 8 0s5 2 8 0 5-2 6-1"
        stroke="var(--on-accent)"
        stroke-width="3"
        fill="none"
        stroke-linecap="round"
        opacity=".55"
      />
    </svg>
    <span v-if="withText" class="logo__text">Rewind</span>
  </span>
</template>

<style scoped>
.logo {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-weight: 800;
  font-size: 1.375rem;
  letter-spacing: -0.02em;
}
</style>
