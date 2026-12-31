<script setup lang="ts">
/**
 * Renders loading / error / empty / content for a query.
 * Slots: default (content), loading, empty.
 */
import ErrorState from './ErrorState.vue'
import EmptyState from './EmptyState.vue'
import type { IconName } from './icons'

withDefaults(
  defineProps<{
    loading: boolean
    error?: unknown
    empty?: boolean
    emptyTitle?: string
    emptyText?: string
    emptyIcon?: IconName
  }>(),
  {
    error: undefined,
    empty: false,
    emptyTitle: 'Nothing here yet',
    emptyText: 'Your first plays arrive within 5 minutes of logging in.',
    emptyIcon: 'music',
  },
)
defineEmits<{ retry: [] }>()
</script>

<template>
  <ErrorState v-if="error" :error="error" @retry="$emit('retry')" />
  <div v-else-if="loading" aria-busy="true" aria-live="polite">
    <span class="visually-hidden">Loading…</span>
    <slot name="loading" />
  </div>
  <slot v-else-if="empty" name="empty">
    <EmptyState :title="emptyTitle" :text="emptyText" :icon="emptyIcon" />
  </slot>
  <slot v-else />
</template>
