<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import BaseButton from './BaseButton.vue'

defineProps<{ title: string }>()
const open = defineModel<boolean>('open', { required: true })
const dialog = ref<HTMLDialogElement | null>(null)
const titleId = `dlg-${Math.random().toString(36).slice(2, 8)}`

watch(
  open,
  (v) => {
    const el = dialog.value
    if (!el) return
    if (v && !el.open) {
      if (typeof el.showModal === 'function') el.showModal()
      else el.setAttribute('open', '')
    }
    if (!v && el.open) {
      if (typeof el.close === 'function') el.close()
      else el.removeAttribute('open')
    }
  },
  { flush: 'post' },
)
onBeforeUnmount(() => dialog.value?.open && dialog.value.close?.())
</script>

<template>
  <dialog
    ref="dialog"
    class="dialog"
    :aria-labelledby="titleId"
    @close="open = false"
    @click.self="open = false"
  >
    <div class="dialog__panel">
      <div class="dialog__head">
        <h2 :id="titleId">{{ title }}</h2>
        <BaseButton
          icon="close"
          icon-only
          variant="ghost"
          size="sm"
          label="Close dialog"
          @click="open = false"
        />
      </div>
      <slot />
      <div v-if="$slots.actions" class="dialog__actions"><slot name="actions" /></div>
    </div>
  </dialog>
</template>

<style scoped>
.dialog {
  border: 0;
  padding: 0;
  background: transparent;
  color: var(--text);
  max-width: min(560px, calc(100vw - 24px));
  width: 100%;
}
.dialog::backdrop {
  background: var(--scrim);
}
.dialog__panel {
  background: var(--bg-raised);
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  padding: 28px;
  display: grid;
  gap: 18px;
  box-shadow: var(--shadow);
}
.dialog__head {
  display: flex;
  justify-content: space-between;
  align-items: start;
  gap: 16px;
}
.dialog__actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  justify-content: flex-end;
}
</style>
