<script setup lang="ts">
/**
 * Renders loading / error / empty / content for a query.
 * Slots: default (content), loading, empty.
 *
 * Empty copy is context-aware: the onboarding line only shows for an account without
 * any plays; otherwise it says that the selected period is empty. While the shell shows
 * a page-level outage error, section errors collapse into a quiet placeholder.
 */
import { computed } from 'vue'
import { useHasPlays, useOutage, isOutageError } from '@/composables/useAppContext'
import BaseButton from './BaseButton.vue'
import EmptyState from './EmptyState.vue'
import ErrorState from './ErrorState.vue'
import type { IconName } from './icons'

const props = withDefaults(
  defineProps<{
    loading: boolean
    error?: unknown
    empty?: boolean
    emptyTitle?: string
    emptyText?: string
    emptyIcon?: IconName
    /** the empty state depends on the selected period (default) */
    periodBound?: boolean
  }>(),
  {
    error: undefined,
    empty: false,
    emptyTitle: undefined,
    emptyText: undefined,
    emptyIcon: 'music',
    periodBound: true,
  },
)
defineEmits<{ retry: [] }>()

const hasPlays = useHasPlays()
const outage = useOutage()
/** brand-new account and no custom copy given: show the onboarding line instead */
const newAccount = computed(
  () => hasPlays.value === false && props.emptyText === undefined && props.periodBound,
)
const title = computed(
  () =>
    props.emptyTitle ??
    (newAccount.value
      ? 'Nothing here yet'
      : props.periodBound
        ? 'No plays in this period'
        : 'Nothing here'),
)
const text = computed(() => {
  if (newAccount.value) return 'Your first plays arrive within 5 minutes of logging in.'
  return props.emptyText ?? (props.periodBound ? 'Try a longer period.' : undefined)
})
const quiet = computed(() => outage.active.value && isOutageError(props.error))
</script>

<template>
  <p v-if="error && quiet" class="qs-quiet" data-testid="section-unavailable">
    Not available while the server is unreachable.
  </p>
  <ErrorState v-else-if="error" :error="error" @retry="$emit('retry')" />
  <div v-else-if="loading" aria-busy="true" aria-live="polite">
    <span class="visually-hidden">Loading…</span>
    <slot name="loading" />
  </div>
  <slot v-else-if="empty" name="empty">
    <EmptyState :title="title" :text="text" :icon="emptyIcon">
      <BaseButton v-if="newAccount" to="/import" variant="primary" icon="upload"
        >Import your full history</BaseButton
      >
    </EmptyState>
  </slot>
  <slot v-else />
</template>

<style scoped>
.qs-quiet {
  padding: 18px 20px;
  border: 2px dashed var(--line-strong);
  border-radius: var(--radius-lg);
  color: var(--text-2);
  font-weight: 600;
}
</style>
