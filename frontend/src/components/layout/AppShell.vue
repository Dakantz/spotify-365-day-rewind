<script setup lang="ts">
import { RouterView } from 'vue-router'
import { provideAppContext } from '@/composables/useAppContext'
import AppFooter from './AppFooter.vue'
import BottomNav from './BottomNav.vue'
import OutageBanner from './OutageBanner.vue'
import TopBar from './TopBar.vue'

provideAppContext()
</script>

<template>
  <a href="#main" class="skip-link">Skip to content</a>
  <TopBar />
  <main id="main" tabindex="-1" class="shell__main">
    <OutageBanner />
    <RouterView />
  </main>
  <AppFooter />
  <BottomNav />
</template>

<style scoped>
.shell__main {
  outline: none;
  min-height: 60vh;
}
</style>
