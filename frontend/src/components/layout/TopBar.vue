<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import AppLogo from '@/components/ui/AppLogo.vue'
import Artwork from '@/components/ui/Artwork.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import Icon from '@/components/ui/Icon.vue'
import { useMe } from '@/composables/useMe'
import ThemeToggle from './ThemeToggle.vue'
import { NAV_ITEMS } from './nav'

const { data: me } = useMe()
const route = useRoute()
const onSettings = computed(() => route.name === 'settings' || route.name === 'import')
const initial = computed(() => me.value?.name.trim().charAt(0).toUpperCase() || '?')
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
        <!-- phones: the Rewind stays one tap away as an icon button -->
        <BaseButton
          to="/rewind"
          variant="primary"
          size="sm"
          icon-only
          icon="story"
          label="Play your Rewind"
          class="topbar__rewind-icon"
          data-testid="topbar-rewind-mobile"
        />
        <ThemeToggle />
        <RouterLink
          to="/settings"
          class="topbar__me"
          :class="{ 'is-active': onSettings }"
          :aria-current="onSettings ? 'page' : undefined"
          title="Settings and account"
          data-testid="nav-settings"
        >
          <Artwork v-if="me?.image_url" :src="me.image_url" :alt="''" :size="36" round />
          <span v-else class="topbar__initial" aria-hidden="true">{{ initial }}</span>
          <span class="topbar__me-label">Settings</span>
          <Icon name="settings" :size="20" class="topbar__gear" />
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
  display: inline-flex;
  align-items: center;
  gap: 10px;
  min-height: 48px;
  padding: 4px 16px 4px 6px;
  border-radius: var(--radius-pill);
  border: 2px solid var(--line-strong);
  color: var(--text-2);
  font-weight: 700;
  text-decoration: none;
  transition:
    background-color var(--dur),
    border-color var(--dur),
    color var(--dur);
}
.topbar__me:hover {
  color: var(--text);
  background: var(--surface);
}
.topbar__me.is-active {
  color: var(--text);
  background: var(--surface-2);
  border-color: var(--accent);
}
.topbar__initial {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: var(--lilac);
  color: #160a2e;
  font-weight: 800;
}
.topbar__gear {
  display: none;
}
.topbar__rewind-icon {
  display: none !important;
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
  .topbar__rewind-icon {
    display: inline-flex !important;
  }
  .topbar__me {
    padding: 4px;
    gap: 0;
  }
  .topbar__me-label {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
    white-space: nowrap;
  }
  .topbar__inner {
    min-height: 64px;
  }
}
</style>
