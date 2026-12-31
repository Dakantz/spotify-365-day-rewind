<script setup lang="ts">
import { computed } from 'vue'
import { errorMessage, isNotFound } from '@/api/client'
import BaseButton from './BaseButton.vue'
import Icon from './Icon.vue'

const props = withDefaults(
  defineProps<{
    error?: unknown
    title?: string
    compact?: boolean
    /** show the Try again button (never shown for 404s: retrying cannot help) */
    retry?: boolean
  }>(),
  {
    error: undefined,
    title: 'Something went wrong',
    compact: false,
    retry: true,
  },
)
defineEmits<{ retry: [] }>()

const message = computed(() => errorMessage(props.error))
const canRetry = computed(() => props.retry && !isNotFound(props.error))
</script>

<template>
  <div class="error" :class="{ 'error--compact': compact }" role="alert">
    <span class="error__icon"><Icon name="info" :size="28" /></span>
    <div class="error__body">
      <h3>{{ title }}</h3>
      <p class="muted" data-testid="error-message">{{ message }}</p>
    </div>
    <BaseButton v-if="canRetry" variant="coral" icon="refresh" @click="$emit('retry')"
      >Try again</BaseButton
    >
    <slot />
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
.error--compact {
  padding: 16px 20px;
}
.error--compact .error__icon {
  width: 44px;
  height: 44px;
}
</style>
