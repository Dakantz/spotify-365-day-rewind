<script setup lang="ts">
import { RouterLink } from 'vue-router'
import Icon from '@/components/ui/Icon.vue'
import { NAV_ITEMS } from './nav'
</script>

<template>
  <nav class="bottomnav" aria-label="Main">
    <RouterLink v-for="item in NAV_ITEMS" :key="item.to" :to="item.to" class="bottomnav__item">
      <Icon :name="item.icon" :size="24" />
      <span>{{ item.label }}</span>
    </RouterLink>
  </nav>
</template>

<style scoped>
.bottomnav {
  position: fixed;
  z-index: 30;
  left: 0;
  right: 0;
  bottom: 0;
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  padding: 6px 6px calc(6px + env(safe-area-inset-bottom));
  background: color-mix(in srgb, var(--bg) 92%, transparent);
  backdrop-filter: saturate(1.4) blur(14px);
  border-top: 1px solid var(--line);
}
.bottomnav__item {
  display: grid;
  justify-items: center;
  align-content: center;
  gap: 2px;
  min-height: 60px;
  border-radius: 16px;
  color: var(--text-2);
  text-decoration: none;
  font-size: 0.8125rem;
  font-weight: 700;
}
.bottomnav__item.router-link-exact-active {
  color: var(--accent-text);
}
.bottomnav__item.router-link-exact-active :deep(svg) {
  stroke-width: 2.6;
}
@media (min-width: 900px) {
  .bottomnav {
    display: none;
  }
}
</style>
