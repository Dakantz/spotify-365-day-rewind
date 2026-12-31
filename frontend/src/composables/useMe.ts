import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed } from 'vue'
import { api } from '@/api/client'
import type { Me, MeUpdate } from '@/api/types'
import { useAuthStore } from '@/stores/auth'

export function useMe() {
  const auth = useAuthStore()
  return useQuery({
    queryKey: ['me'],
    queryFn: () => api.me(),
    enabled: computed(() => auth.isLoggedIn),
    staleTime: 5 * 60_000,
  })
}

export function useUpdateMe() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (patch: MeUpdate) => api.updateMe(patch),
    onMutate: async (patch) => {
      await client.cancelQueries({ queryKey: ['me'] })
      const previous = client.getQueryData<Me>(['me'])
      if (previous) client.setQueryData<Me>(['me'], { ...previous, ...patch })
      return { previous }
    },
    onError: (_err, _patch, ctx) => {
      if (ctx?.previous) client.setQueryData(['me'], ctx.previous)
    },
    onSuccess: (me) => client.setQueryData(['me'], me),
  })
}
