<script setup lang="ts">
/** One page-level error with a single retry, shown when the API is unreachable. */
import BaseButton from '@/components/ui/BaseButton.vue'
import Icon from '@/components/ui/Icon.vue'
import { useOutage } from '@/composables/useAppContext'

const outage = useOutage()
</script>

<template>
  <div v-if="outage.active.value" class="outage container" role="alert" data-testid="outage">
    <div class="outage__card">
      <span class="outage__icon"><Icon name="alert" :size="28" /></span>
      <div class="outage__text">
        <h2 class="outage__title">Rewind can't reach its server</h2>
        <p>Your stats are safe. Check your connection, or try again in a moment.</p>
      </div>
      <BaseButton
        variant="coral"
        size="lg"
        icon="refresh"
        :loading="outage.retrying.value"
        data-testid="outage-retry"
        @click="outage.retry()"
        >Try again</BaseButton
      >
    </div>
  </div>
</template>

<style scoped>
.outage {
  padding-top: 24px;
}
.outage__card {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 16px 20px;
  padding: 24px;
  border-radius: var(--radius-lg);
  background: var(--surface);
  border: 2px solid var(--coral);
}
.outage__icon {
  display: grid;
  place-items: center;
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: var(--coral);
  color: var(--on-coral);
  flex: none;
}
.outage__text {
  flex: 1 1 260px;
  display: grid;
  gap: 4px;
}
.outage__title {
  font-size: 1.375rem;
}
.outage__text p {
  color: var(--text-2);
}
</style>
