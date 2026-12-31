import { defineStore } from 'pinia'
import { ref, watch } from 'vue'
import type { PeriodKey } from '@/utils/period'
import { parseIsoDate, toIsoDate } from '@/utils/format'

const KEY = 'rewind.period'

interface Persisted {
  key: PeriodKey
  customFrom?: string
  customTo?: string
}

function load(): Persisted {
  try {
    const raw = localStorage.getItem(KEY)
    if (raw) return JSON.parse(raw) as Persisted
  } catch {
    /* ignore */
  }
  return { key: '4w' }
}

export const usePeriodStore = defineStore('period', () => {
  const initial = load()
  const key = ref<PeriodKey>(initial.key)
  const today = new Date()
  const customFrom = ref<string>(
    initial.customFrom ?? toIsoDate(new Date(today.getFullYear(), today.getMonth(), 1)),
  )
  const customTo = ref<string>(initial.customTo ?? toIsoDate(today))

  watch([key, customFrom, customTo], () => {
    try {
      localStorage.setItem(
        KEY,
        JSON.stringify({ key: key.value, customFrom: customFrom.value, customTo: customTo.value }),
      )
    } catch {
      /* ignore */
    }
  })

  const custom = () => ({ from: parseIsoDate(customFrom.value), to: parseIsoDate(customTo.value) })

  return { key, customFrom, customTo, custom }
})
