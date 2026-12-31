import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/client'
import { tokenStorage } from '@/api/token'

const STATE_KEY = 'rewind.oauth_state'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(tokenStorage.get())
  const isLoggedIn = computed(() => !!token.value)

  /** Ask the backend for the authorize URL and leave the app. */
  async function beginLogin(): Promise<void> {
    const redirectUri = `${window.location.origin}/callback`
    const { url, state } = await api.login(redirectUri)
    sessionStorage.setItem(STATE_KEY, state)
    window.location.assign(url)
  }

  /** Complete the OAuth round-trip. Throws when the state does not match. */
  async function completeLogin(code: string, state: string | null): Promise<void> {
    const expected = sessionStorage.getItem(STATE_KEY)
    sessionStorage.removeItem(STATE_KEY)
    if (!expected || !state || expected !== state) {
      throw new Error('The login could not be verified. Please try again.')
    }
    const res = await api.callback({ code, redirect_uri: `${window.location.origin}/callback` })
    tokenStorage.set(res.token)
    token.value = res.token
  }

  function logout(): void {
    tokenStorage.clear()
    token.value = null
  }

  /** Sync after the API client cleared the token on a 401. */
  function syncFromStorage(): void {
    token.value = tokenStorage.get()
  }

  return { token, isLoggedIn, beginLogin, completeLogin, logout, syncFromStorage }
})
