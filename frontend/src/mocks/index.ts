/** Installs the in-memory mock API in place of the network transport. */
import { setFetch } from '@/api/client'
import { createMockFetch } from './handlers'

export function installMockApi(latency = 220): void {
  setFetch(createMockFetch({ latency }))
  console.info('[rewind] mock API enabled (VITE_MOCK=1)')
}
