<script setup lang="ts">
import { computed } from 'vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import { useThemeStore } from '@/stores/theme'

const theme = useThemeStore()
const label = computed(() =>
  theme.resolved === 'dark' ? 'Switch to light theme' : 'Switch to dark theme',
)
</script>

<template>
  <BaseButton
    variant="ghost"
    size="sm"
    icon-only
    :icon="theme.resolved === 'dark' ? 'sun' : 'moon'"
    :label="label"
    data-testid="theme-toggle"
    @click="theme.toggle()"
  />
</template>
