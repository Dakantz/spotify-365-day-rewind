import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'

export type ThemeMode = 'system' | 'light' | 'dark'
const KEY = 'rewind.theme'

function systemPrefersLight(): boolean {
  return typeof matchMedia === 'function' && matchMedia('(prefers-color-scheme: light)').matches
}

export function applyTheme(mode: ThemeMode): void {
  const root = document.documentElement
  if (mode === 'system') root.removeAttribute('data-theme')
  else root.setAttribute('data-theme', mode)
}

export const useThemeStore = defineStore('theme', () => {
  const stored = (typeof localStorage !== 'undefined' &&
    localStorage.getItem(KEY)) as ThemeMode | null
  const mode = ref<ThemeMode>(stored ?? 'system')
  const systemLight = ref(systemPrefersLight())

  if (typeof matchMedia === 'function') {
    matchMedia('(prefers-color-scheme: light)').addEventListener?.('change', (e) => {
      systemLight.value = e.matches
    })
  }

  const resolved = computed<'light' | 'dark'>(() =>
    mode.value === 'system' ? (systemLight.value ? 'light' : 'dark') : mode.value,
  )

  watch(
    mode,
    (m) => {
      applyTheme(m)
      try {
        if (m === 'system') localStorage.removeItem(KEY)
        else localStorage.setItem(KEY, m)
      } catch {
        /* ignore */
      }
    },
    { immediate: true },
  )

  function toggle(): void {
    mode.value = resolved.value === 'dark' ? 'light' : 'dark'
  }

  return { mode, resolved, toggle }
})
