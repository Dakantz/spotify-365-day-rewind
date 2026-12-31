<script setup lang="ts">
import { RouterLink } from 'vue-router'
import AppLogo from '@/components/ui/AppLogo.vue'
import Artwork from '@/components/ui/Artwork.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import Icon from '@/components/ui/Icon.vue'
import { useMe } from '@/composables/useMe'
import ThemeToggle from './ThemeToggle.vue'
import { NAV_ITEMS } from './nav'

const { data: me } = useMe()
</script>

<template>
  <header class="topbar">
    <div class="container topbar__inner">
      <RouterLink to="/" class="topbar__brand" aria-label="Rewind home"><AppLogo /></RouterLink>
      <nav class="topbar__nav" aria-label="Main">
        <RouterLink v-for="item in NAV_ITEMS" :key="item.to" :to="item.to" class="topbar__link">
          <Icon :name="item.icon" :size="20" />{{ item.label }}
        </RouterLink>
      </nav>
      <div class="topbar__actions">
        <BaseButton to="/rewind" variant="primary" size="sm" icon="story" class="topbar__rewind"
          >Rewind</BaseButton
        >
        <ThemeToggle />
        <RouterLink to="/settings" class="topbar__me" aria-label="Settings and account">
          <Artwork :src="me?.image_url" :alt="''" :size="44" round />
        </RouterLink>
      </div>
    </div>
  </header>
</template>

<style scoped>
.topbar {
  position: sticky;
  top: 0;
  z-index: 30;
  background: color-mix(in srgb, var(--bg) 88%, transparent);
  backdrop-filter: saturate(1.4) blur(14px);
  border-bottom: 1px solid var(--line);
}
.topbar__inner {
  display: flex;
  align-items: center;
  gap: 24px;
  min-height: 76px;
}
.topbar__brand {
  text-decoration: none;
  display: inline-flex;
  min-height: var(--tap);
  align-items: center;
}
.topbar__nav {
  display: flex;
  gap: 4px;
  flex: 1;
}
.topbar__link {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 48px;
  padding: 0 16px;
  border-radius: var(--radius-pill);
  color: var(--text-2);
  font-weight: 700;
  text-decoration: none;
  transition:
    background-color var(--dur),
    color var(--dur);
}
.topbar__link:hover {
  color: var(--text);
  background: var(--surface);
}
.topbar__link.router-link-exact-active,
.topbar__link[aria-current='page'] {
  color: var(--text);
  background: var(--surface-2);
}
.topbar__actions {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-left: auto;
}
.topbar__me {
  border-radius: 50%;
  display: block;
}
.topbar__me:focus-visible {
  border-radius: 50%;
}
@media (max-width: 1080px) {
  .topbar__link {
    padding: 0 12px;
  }
  .topbar__link :deep(svg) {
    display: none;
  }
}
@media (max-width: 899px) {
  .topbar__nav,
  .topbar__rewind {
    display: none;
  }
  .topbar__inner {
    min-height: 64px;
  }
}
</style>
