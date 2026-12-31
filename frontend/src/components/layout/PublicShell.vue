<script setup lang="ts">
import { RouterLink, RouterView } from 'vue-router'
import AppLogo from '@/components/ui/AppLogo.vue'
import AppFooter from './AppFooter.vue'
import ThemeToggle from './ThemeToggle.vue'
</script>

<template>
  <a href="#main" class="skip-link">Skip to content</a>
  <header class="pub">
    <div class="container pub__inner">
      <RouterLink to="/" class="pub__brand" aria-label="Rewind home"><AppLogo /></RouterLink>
      <nav class="pub__nav" aria-label="Main">
        <RouterLink to="/about" class="pub__link">About</RouterLink>
        <ThemeToggle />
      </nav>
    </div>
  </header>
  <main id="main" tabindex="-1" class="pub__main"><RouterView /></main>
  <AppFooter class="pub__footer" />
</template>

<style scoped>
.pub {
  position: absolute;
  z-index: 10;
  inset: 0 0 auto;
}
.pub__inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 80px;
}
.pub__brand {
  text-decoration: none;
  min-height: var(--tap);
  display: inline-flex;
  align-items: center;
}
.pub__nav {
  display: flex;
  align-items: center;
  gap: 8px;
}
.pub__link {
  display: inline-flex;
  align-items: center;
  min-height: var(--tap);
  padding: 0 16px;
  font-weight: 700;
  text-decoration: none;
  border-radius: var(--radius-pill);
}
.pub__link:hover {
  background: var(--surface);
}
.pub__main {
  outline: none;
}
.pub__footer {
  padding-bottom: 40px;
}
</style>
