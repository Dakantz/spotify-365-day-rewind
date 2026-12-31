<script setup lang="ts">
/** "This X isn't here" state for unknown ids (404). No retry: it would not help. */
import BaseButton from './BaseButton.vue'
import Icon from './Icon.vue'
import type { IconName } from './icons'

withDefaults(defineProps<{ title: string; text?: string; icon?: IconName }>(), {
  text: undefined,
  icon: 'search',
})
</script>

<template>
  <section class="nfs container" role="status" data-testid="not-found-state">
    <span class="nfs__icon"><Icon :name="icon" :size="36" /></span>
    <h1 class="nfs__title">{{ title }}</h1>
    <p v-if="text" class="nfs__text">{{ text }}</p>
    <div class="nfs__actions">
      <slot>
        <BaseButton to="/" variant="primary" size="lg" icon="home">Back home</BaseButton>
      </slot>
    </div>
  </section>
</template>

<style scoped>
.nfs {
  display: grid;
  justify-items: center;
  gap: 14px;
  padding-block: clamp(48px, 8vw, 96px);
  text-align: center;
}
.nfs__icon {
  display: grid;
  place-items: center;
  width: 88px;
  height: 88px;
  border-radius: 50%;
  background: var(--yellow);
  color: var(--on-yellow);
}
.nfs__title {
  font-size: var(--fs-h1, 2.5rem);
}
.nfs__text {
  color: var(--text-2);
  max-width: 48ch;
}
.nfs__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 12px;
  margin-top: 8px;
}
</style>
