<script setup lang="ts">
import { computed } from 'vue'
import { ApiError } from '@/api/client'
import BaseButton from './BaseButton.vue'
import Icon from './Icon.vue'

const props = withDefaults(defineProps<{ error?: unknown; title?: string; compact?: boolean }>(), {
  error: undefined,
  title: 'Something went wrong',
  compact: false,
})
defineEmits<{ retry: [] }>()

const message = computed(() => {
  const e = props.error
  if (e instanceof ApiError && e.status === 404) return 'We could not find that.'
  if (e instanceof ApiError && e.status >= 500)
    return 'The server had a hiccup. Give it another go.'
  if (e instanceof TypeError) return 'Could not reach the server. Check your connection.'
  return e instanceof Error ? e.message : 'Please try again in a moment.'
})
</script>

<template>
  <div class="error" :class="{ 'error--compact': compact }" role="alert">
    <span class="error__icon"><Icon name="info" :size="28" /></span>
    <div class="error__body">
      <h3>{{ title }}</h3>
      <p class="muted">{{ message }}</p>
    </div>
    <BaseButton variant="coral" icon="refresh" @click="$emit('retry')">Try again</BaseButton>
  </div>
</template>

<style scoped>
.error {
  display: flex;
  align-items: center;
  gap: 16px 20px;
  flex-wrap: wrap;
  padding: 24px;
  border-radius: var(--radius-lg);
  background: var(--surface);
}
.error__icon {
  display: grid;
  place-items: center;
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: var(--coral);
  color: var(--on-coral);
  flex: none;
}
.error__body {
  flex: 1 1 220px;
  display: grid;
  gap: 4px;
}
</style>
