<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, type RouteLocationRaw } from 'vue-router'
import Icon from './Icon.vue'
import type { IconName } from './icons'

const props = withDefaults(
  defineProps<{
    variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'inverse' | 'coral' | 'yellow'
    size?: 'md' | 'lg' | 'sm'
    to?: RouteLocationRaw
    href?: string
    type?: 'button' | 'submit'
    icon?: IconName
    iconRight?: IconName
    loading?: boolean
    disabled?: boolean
    block?: boolean
    iconOnly?: boolean
    label?: string
  }>(),
  {
    variant: 'secondary',
    size: 'md',
    type: 'button',
    to: undefined,
    href: undefined,
    icon: undefined,
    iconRight: undefined,
    label: undefined,
  },
)

const tag = computed(() => (props.to ? RouterLink : props.href ? 'a' : 'button'))
const attrs = computed(() => {
  if (props.to) return { to: props.to }
  if (props.href) return { href: props.href, target: '_blank', rel: 'noopener noreferrer' }
  return { type: props.type, disabled: props.disabled || props.loading }
})
</script>

<template>
  <component
    :is="tag"
    v-bind="attrs"
    class="btn"
    :class="[
      `btn--${variant}`,
      `btn--${size}`,
      { 'btn--block': block, 'btn--icon': iconOnly, 'is-loading': loading },
    ]"
    :aria-label="label"
    :aria-busy="loading || undefined"
  >
    <span v-if="loading" class="btn__spinner" aria-hidden="true" />
    <Icon v-else-if="icon" :name="icon" :size="size === 'lg' ? 26 : 22" />
    <span v-if="!iconOnly" class="btn__label"><slot /></span>
    <Icon v-if="iconRight && !iconOnly" :name="iconRight" :size="size === 'lg' ? 26 : 22" />
  </component>
</template>

<style scoped>
.btn {
  --h: var(--btn-h);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: var(--h);
  padding: 0 28px;
  border: 2px solid transparent;
  border-radius: var(--radius-pill);
  font-weight: 700;
  font-size: 1.0625rem;
  line-height: 1.1;
  text-decoration: none;
  white-space: nowrap;
  user-select: none;
  transition:
    transform var(--dur) var(--ease-out),
    background-color var(--dur),
    border-color var(--dur),
    color var(--dur);
  -webkit-tap-highlight-color: transparent;
}
.btn:hover:not(:disabled) {
  transform: translateY(-1px) scale(1.02);
}
.btn:active:not(:disabled) {
  transform: scale(0.97);
}
.btn:focus-visible {
  outline: 3px solid var(--focus);
  outline-offset: 3px;
  border-radius: var(--radius-pill);
}
.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.btn--lg {
  --h: var(--btn-h-lg);
  padding: 0 36px;
  font-size: 1.1875rem;
}
.btn--sm {
  --h: var(--tap);
  padding: 0 18px;
  font-size: 1rem;
}
.btn--icon {
  width: var(--h);
  padding: 0;
}
.btn--block {
  width: 100%;
}
.btn--primary {
  background: var(--accent);
  color: var(--on-accent);
}
.btn--primary:hover:not(:disabled) {
  background: var(--green-strong);
}
.btn--secondary {
  background: var(--surface-2);
  color: var(--text);
}
.btn--secondary:hover:not(:disabled) {
  background: var(--surface-3);
}
.btn--ghost {
  background: transparent;
  color: var(--text);
  border-color: var(--line-strong);
}
.btn--ghost:hover:not(:disabled) {
  border-color: var(--text);
}
.btn--danger {
  background: var(--danger);
  color: var(--on-danger);
}
.btn--inverse {
  background: var(--ink);
  color: #fff;
}
.btn--coral {
  background: var(--coral);
  color: var(--on-coral);
}
.btn--yellow {
  background: var(--yellow);
  color: var(--on-yellow);
}
.btn__label {
  overflow: hidden;
  text-overflow: ellipsis;
}
.btn__spinner {
  width: 20px;
  height: 20px;
  border: 3px solid currentColor;
  border-right-color: transparent;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
