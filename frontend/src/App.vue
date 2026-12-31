<script setup lang="ts">
import { computed } from 'vue'
import { RouterView, useRoute } from 'vue-router'
import AppShell from '@/components/layout/AppShell.vue'
import PublicShell from '@/components/layout/PublicShell.vue'
import ToastHost from '@/components/ui/ToastHost.vue'
import { useAuthStore } from '@/stores/auth'
import { useThemeStore } from '@/stores/theme'

const route = useRoute()
const auth = useAuthStore()
useThemeStore()

const layout = computed(() => {
  if (route.meta.layout === 'bare') return 'bare'
  return auth.isLoggedIn ? 'shell' : 'public'
})
</script>

<template>
  <RouterView v-if="layout === 'bare'" />
  <AppShell v-else-if="layout === 'shell'" />
  <PublicShell v-else />
  <ToastHost />
</template>
