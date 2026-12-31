<script setup lang="ts">
import { useToastStore } from '@/stores/toast'
const toasts = useToastStore()
</script>

<template>
  <div class="toasts" role="status" aria-live="polite">
    <TransitionGroup name="toast">
      <button
        v-for="t in toasts.toasts"
        :key="t.id"
        type="button"
        class="toast"
        :class="`toast--${t.tone}`"
        @click="toasts.dismiss(t.id)"
      >
        {{ t.text }}
      </button>
    </TransitionGroup>
  </div>
</template>

<style scoped>
.toasts {
  position: fixed;
  z-index: 90;
  left: 50%;
  bottom: calc(96px + env(safe-area-inset-bottom));
  transform: translateX(-50%);
  display: grid;
  gap: 10px;
  width: min(480px, calc(100vw - 32px));
}
@media (min-width: 900px) {
  .toasts {
    bottom: 32px;
  }
}
.toast {
  min-height: 56px;
  padding: 14px 22px;
  border: 0;
  border-radius: var(--radius);
  background: var(--text);
  color: var(--bg);
  font-weight: 600;
  text-align: left;
  box-shadow: var(--shadow);
}
.toast--error {
  background: var(--coral);
  color: var(--on-coral);
}
.toast-enter-active,
.toast-leave-active {
  transition:
    transform 240ms var(--ease-out),
    opacity 240ms;
}
.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(12px);
}
</style>
