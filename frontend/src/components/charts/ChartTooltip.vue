<script setup lang="ts">
defineProps<{ x: number; y: number; visible: boolean }>()
</script>

<template>
  <div v-show="visible" class="tip" :style="{ left: `${x}px`, top: `${y}px` }" role="presentation">
    <slot />
  </div>
</template>

<style scoped>
.tip {
  position: absolute;
  z-index: 5;
  transform: translate(-50%, calc(-100% - 12px));
  padding: 8px 12px;
  border-radius: 12px;
  background: var(--text);
  color: var(--bg);
  font-size: 0.875rem;
  font-weight: 600;
  line-height: 1.3;
  white-space: nowrap;
  pointer-events: none;
  box-shadow: var(--shadow);
}
</style>
