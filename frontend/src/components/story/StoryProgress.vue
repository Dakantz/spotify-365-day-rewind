<script setup lang="ts">
defineProps<{ count: number; index: number; progress: number }>()
</script>

<template>
  <div class="progress" aria-hidden="true">
    <span v-for="i in count" :key="i" class="progress__seg">
      <span
        class="progress__fill"
        :style="{ transform: `scaleX(${i - 1 < index ? 1 : i - 1 === index ? progress : 0})` }"
      />
    </span>
  </div>
</template>

<style scoped>
.progress {
  display: flex;
  gap: 5px;
}
.progress__seg {
  flex: 1;
  height: 5px;
  border-radius: 999px;
  background: color-mix(in srgb, currentColor 28%, transparent);
  overflow: hidden;
}
.progress__fill {
  display: block;
  height: 100%;
  background: currentColor;
  transform-origin: left;
  transition: transform 100ms linear;
}
</style>
