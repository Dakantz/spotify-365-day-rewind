import { QueryClient, VueQueryPlugin } from '@tanstack/vue-query'
import { createPinia } from 'pinia'
import { createApp } from 'vue'
import { ApiError, setUnauthorizedHandler } from '@/api/client'
import App from './App.vue'
import { router } from './router'
import { useAuthStore } from './stores/auth'
import './styles/base.css'

async function bootstrap() {
  if (import.meta.env.VITE_MOCK === '1') {
    const { installMockApi } = await import('./mocks')
    installMockApi()
  }

  const app = createApp(App)
  const pinia = createPinia()
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: {
        refetchOnWindowFocus: false,
        retry: (count, error) => !(error instanceof ApiError && error.status < 500) && count < 2,
      },
    },
  })

  app.use(pinia)
  app.use(router)
  app.use(VueQueryPlugin, { queryClient })

  const auth = useAuthStore()
  setUnauthorizedHandler(() => {
    auth.syncFromStorage()
    queryClient.clear()
    if (!router.currentRoute.value.meta.public) router.push({ name: 'home' })
  })

  app.mount('#app')
}

void bootstrap()
