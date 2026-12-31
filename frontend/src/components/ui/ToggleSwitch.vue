<script setup lang="ts">
defineProps<{ label: string; description?: string; disabled?: boolean }>()
const model = defineModel<boolean>({ required: true })
const id = `sw-${Math.random().toString(36).slice(2, 8)}`
</script>

<template>
  <div class="toggle">
    <div class="toggle__text">
      <label :for="id" class="toggle__label">{{ label }}</label>
      <p v-if="description" :id="`${id}-d`" class="toggle__desc">{{ description }}</p>
    </div>
    <button
      :id="id"
      type="button"
      role="switch"
      class="toggle__switch"
      :aria-checked="model"
      :aria-describedby="description ? `${id}-d` : undefined"
      :disabled="disabled"
      @click="model = !model"
    >
      <span class="toggle__knob" />
    </button>
  </div>
</template>

<style scoped>
.toggle {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  min-height: 64px;
}
.toggle__text {
  display: grid;
  gap: 2px;
}
.toggle__label {
  font-weight: 700;
  font-size: 1.0625rem;
  cursor: pointer;
}
.toggle__desc {
  color: var(--text-2);
  font-size: 0.9375rem;
}
.toggle__switch {
  position: relative;
  flex: none;
  width: 68px;
  height: 40px;
  border: 0;
  border-radius: var(--radius-pill);
  background: var(--surface-3);
  transition: background-color var(--dur);
}
.toggle__switch[aria-checked='true'] {
  background: var(--accent);
}
.toggle__knob {
  position: absolute;
  top: 4px;
  left: 4px;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: #fff;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.3);
  transition: transform var(--dur) var(--ease-out);
}
.toggle__switch[aria-checked='true'] .toggle__knob {
  transform: translateX(28px);
}
.toggle__switch:focus-visible {
  border-radius: var(--radius-pill);
}
</style>
