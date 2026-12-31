<script setup lang="ts">
import Icon from './Icon.vue'
import type { IconName } from './icons'

withDefaults(defineProps<{ title: string; text?: string; icon?: IconName }>(), {
  text: undefined,
  icon: 'music',
})
</script>

<template>
  <div class="empty" role="status">
    <span class="empty__icon"><Icon :name="icon" :size="32" /></span>
    <h3 class="empty__title">{{ title }}</h3>
    <p v-if="text" class="empty__text">{{ text }}</p>
    <div v-if="$slots.default" class="empty__action"><slot /></div>
  </div>
</template>

<style scoped>
.empty {
  display: grid;
  justify-items: center;
  text-align: center;
  gap: 10px;
  padding: 40px 20px;
  border-radius: var(--radius-lg);
  background: var(--surface);
}
.empty__icon {
  display: grid;
  place-items: center;
  width: 72px;
  height: 72px;
  border-radius: 50%;
  background: var(--yellow);
  color: var(--on-yellow);
  margin-bottom: 6px;
}
.empty__text {
  color: var(--text-2);
  max-width: 44ch;
}
.empty__action {
  margin-top: 10px;
}
</style>
