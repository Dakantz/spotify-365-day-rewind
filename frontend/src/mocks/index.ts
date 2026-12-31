/** Installs the in-memory mock API in place of the network transport. */
import { setFetch, setUploader } from '@/api/client'
import { createMockFetch, createMockUploader } from './handlers'

export function installMockApi(latency = 220): void {
  setFetch(createMockFetch({ latency }))
  setUploader(createMockUploader())
  console.info('[rewind] mock API enabled (VITE_MOCK=1)')
}
