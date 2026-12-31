/** Full-history import: upload with progress, live job polling, and recent imports. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, ref, watch, type Ref } from 'vue'
import { api, IMPORT_LIMITS, type UploadProgress } from '@/api/client'
import type { ImportState, ImportStatus } from '@/api/types'

export const POLL_MS = 2000
const RUNNING: readonly ImportState[] = ['queued', 'resolving', 'importing']

export const isRunning = (s: ImportStatus | null | undefined): boolean =>
  !!s && RUNNING.includes(s.state)

/** Query keys that hold the user's own stats (everything an import can change). */
const IMPORT_KEYS = new Set(['imports', 'import'])

export interface FileProblem {
  file?: string
  message: string
}

/** Client-side check mirroring the backend limits (1–100 .zip/.json files, ≤ 300 MB). */
export function validateFiles(files: readonly File[]): FileProblem | null {
  if (!files.length) return { message: 'Choose at least one file.' }
  if (files.length > IMPORT_LIMITS.maxFiles)
    return { message: `That is ${files.length} files; upload at most ${IMPORT_LIMITS.maxFiles}.` }
  const bad = files.find((f) => !/\.(zip|json)$/i.test(f.name))
  if (bad)
    return {
      file: bad.name,
      message: `${bad.name} is not a .zip or .json file. Upload the zip from Spotify, or the JSON files inside it.`,
    }
  const total = files.reduce((a, f) => a + f.size, 0)
  if (total > IMPORT_LIMITS.maxBytes)
    return { message: 'Those files add up to more than 300 MB. Upload them in two batches.' }
  return null
}

export function useImports() {
  const client = useQueryClient()
  const currentId: Ref<string | null> = ref(null)
  const uploadProgress = ref<UploadProgress | null>(null)

  const list = useQuery({
    queryKey: ['imports'],
    queryFn: () => api.imports(),
    refetchInterval: (q) => (q.state.data?.some(isRunning) ? POLL_MS * 2 : false),
  })

  // follow the newest running import (e.g. after a reload) unless one was just started
  watch(
    () => list.data.value,
    (items) => {
      if (currentId.value || !items?.length) return
      const running = items.find(isRunning)
      if (running) currentId.value = running.id
    },
    { immediate: true },
  )

  const job = useQuery({
    queryKey: ['import', currentId],
    queryFn: () => api.importStatus(currentId.value!),
    enabled: computed(() => !!currentId.value),
    refetchInterval: (q) => (isRunning(q.state.data) ? POLL_MS : false),
  })

  const upload = useMutation({
    mutationFn: (files: File[]) => {
      uploadProgress.value = { loaded: 0, total: files.reduce((a, f) => a + f.size, 0) }
      return api.startImport(files, { onProgress: (p) => (uploadProgress.value = p) })
    },
    onSuccess: (status) => {
      client.setQueryData(['import', status.id], status)
      currentId.value = status.id
      void client.invalidateQueries({ queryKey: ['imports'] })
    },
    onSettled: () => {
      uploadProgress.value = null
    },
  })

  // when a job finishes: refresh every stats query and the account (first play, totals)
  const finished = ref<ImportStatus | null>(null)
  watch(
    () => job.data.value,
    (now, before) => {
      if (now && before && now.id === before.id && isRunning(before) && !isRunning(now)) {
        finished.value = now
        void client.invalidateQueries({
          predicate: (q) => !IMPORT_KEYS.has(String(q.queryKey[0])),
        })
        void client.invalidateQueries({ queryKey: ['imports'] })
      }
    },
  )

  function reset() {
    currentId.value = null
    finished.value = null
    upload.reset()
  }

  return {
    list,
    job,
    current: computed(() => job.data.value ?? null),
    currentId,
    upload,
    uploadProgress,
    finished,
    reset,
  }
}
