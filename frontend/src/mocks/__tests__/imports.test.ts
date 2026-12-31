import { afterEach, describe, expect, it } from 'vitest'
import {
  createImport,
  getImport,
  IMPORT_PHASES_MS,
  ImportHttpError,
  listImports,
  resetImports,
} from '../imports'

const T0 = Date.UTC(2026, 11, 31, 10, 0, 0)
const { queued, resolving, importing } = IMPORT_PHASES_MS
const file = (name: string, size = 50_000) => ({ name, size })

describe('mock import job', () => {
  afterEach(() => resetImports())

  it('walks through queued → resolving → importing → done with monotonic progress', () => {
    const s = createImport([file('my_spotify_data.zip')], T0)
    expect(s.state).toBe('queued')
    expect(s.kind).toBe('extended')
    const states: string[] = []
    let last = -1
    for (let t = 0; t <= queued + resolving + importing + 500; t += 250) {
      const cur = getImport(s.id, T0 + t)
      if (states.at(-1) !== cur.state) states.push(cur.state)
      expect(cur.progress).toBeGreaterThanOrEqual(last)
      last = cur.progress
    }
    expect(states).toEqual(['queued', 'resolving', 'importing', 'done'])
    const done = getImport(s.id, T0 + 60_000)
    expect(done.progress).toBe(1)
    expect(done.plays_imported + done.plays_existing + done.plays_unresolved).toBe(done.plays)
    expect(listImports(T0 + 60_000)).toHaveLength(1)
  })

  it('answers 415 / 413 / 409 like the backend', () => {
    expect(() => createImport([file('notes.txt')], T0)).toThrow(ImportHttpError)
    try {
      createImport([file('big.zip', 301 * 1024 * 1024)], T0)
    } catch (e) {
      expect((e as ImportHttpError).status).toBe(413)
    }
    createImport([file('a.json')], T0)
    try {
      createImport([file('b.json')], T0 + 100)
      expect.unreachable()
    } catch (e) {
      expect((e as ImportHttpError).status).toBe(409)
    }
  })

  it('fails while resolving for a "broken" upload', () => {
    const s = createImport([file('broken.json')], T0)
    const cur = getImport(s.id, T0 + queued + resolving * 0.8)
    expect(cur.state).toBe('failed')
    expect(cur.error).toMatch(/could not be reached/)
  })
})
