<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppLogo from '@/components/ui/AppLogo.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import WaveBackground from '@/components/ui/WaveBackground.vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const error = ref<string | null>(null)

onMounted(async () => {
  const code = typeof route.query.code === 'string' ? route.query.code : null
  const state = typeof route.query.state === 'string' ? route.query.state : null
  if (route.query.error || !code) {
    error.value = 'The login was cancelled or did not complete.'
    return
  }
  try {
    await auth.completeLogin(code, state)
    await router.replace('/')
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Login failed.'
  }
})
</script>

<template>
  <main class="cb">
    <WaveBackground :seed="4" :coverage="0.45" />
    <div class="cb__inner">
      <AppLogo :size="56" />
      <template v-if="!error">
        <h1>Logging you in…</h1>
        <p class="muted" role="status">Hang tight, this only takes a second.</p>
        <span class="cb__spinner" aria-hidden="true" />
      </template>
      <template v-else>
        <h1>That did not work</h1>
        <p class="muted" role="alert">{{ error }}</p>
        <BaseButton to="/" variant="primary" size="lg">Back to start</BaseButton>
      </template>
    </div>
  </main>
</template>

<style scoped>
.cb {
  position: relative;
  isolation: isolate;
  min-height: 100dvh;
  display: grid;
  place-items: center;
  overflow: hidden;
  padding: 24px;
}
.cb__inner {
  position: relative;
  z-index: 1;
  display: grid;
  justify-items: center;
  gap: 16px;
  text-align: center;
}
.cb__spinner {
  width: 44px;
  height: 44px;
  border: 5px solid var(--accent);
  border-right-color: transparent;
  border-radius: 50%;
  animation: spin 0.9s linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
