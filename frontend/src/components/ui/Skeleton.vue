<script setup lang="ts">
withDefaults(
  defineProps<{ width?: string; height?: string; radius?: string; circle?: boolean }>(),
  { width: '100%', height: '1em', radius: '10px', circle: false },
)
</script>

<template>
  <span
    class="skeleton"
    aria-hidden="true"
    :style="{ width, height: circle ? width : height, borderRadius: circle ? '50%' : radius }"
  />
</template>

<style scoped>
.skeleton {
  display: block;
  position: relative;
  overflow: hidden;
  background: var(--skeleton);
}
.skeleton::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(90deg, transparent, var(--skeleton-hi), transparent);
  animation: skeleton-shimmer 1.4s ease-in-out infinite;
}
@media (prefers-reduced-motion: reduce) {
  .skeleton::after {
    display: none;
  }
}
</style>
