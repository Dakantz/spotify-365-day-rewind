<script setup lang="ts">
import { computed, ref } from 'vue'

const props = withDefaults(
  defineProps<{
    src?: string | null
    alt?: string
    size?: number | string
    round?: boolean
    radius?: string
    eager?: boolean
  }>(),
  { src: null, alt: '', size: '100%', round: false, radius: 'var(--radius)', eager: false },
)

const failed = ref(false)
const style = computed(() => {
  const s = typeof props.size === 'number' ? `${props.size}px` : props.size
  return { width: s, borderRadius: props.round ? '50%' : props.radius }
})
</script>

<template>
  <div class="art" :style="style">
    <img
      v-if="src && !failed"
      :src="src"
      :alt="alt"
      :loading="eager ? 'eager' : 'lazy'"
      decoding="async"
      draggable="false"
      @error="failed = true"
    />
    <svg
      v-else
      viewBox="0 0 24 24"
      class="art__fallback"
      :aria-label="alt || undefined"
      :role="alt ? 'img' : undefined"
      :aria-hidden="alt ? undefined : 'true'"
    >
      <path
        d="M9 18V5l11-2v13M9 18a3 3 0 1 1-3-3h3M20 16a3 3 0 1 1-3-3h3"
        fill="none"
        stroke="currentColor"
        stroke-width="1.6"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
    </svg>
  </div>
</template>

<style scoped>
.art {
  position: relative;
  aspect-ratio: 1;
  overflow: hidden;
  background: var(--surface-2);
  flex: none;
}
.art img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.art__fallback {
  position: absolute;
  inset: 28%;
  width: 44%;
  height: 44%;
  color: var(--text-3);
}
</style>
