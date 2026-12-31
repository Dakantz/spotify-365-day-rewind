import { describe, expect, it } from 'vitest'
import { isRunning, validateFiles } from '../useImports'

const f = (name: string, size = 10) => new File([new Uint8Array(size)], name)

describe('validateFiles', () => {
  it('accepts zip and json files', () => {
    expect(validateFiles([f('my_spotify_data.zip'), f('StreamingHistory_music_0.json')])).toBeNull()
  })
  it('rejects other types, too many files and empty selections', () => {
    expect(validateFiles([f('notes.txt')])?.file).toBe('notes.txt')
    expect(validateFiles(Array.from({ length: 101 }, (_, i) => f(`${i}.json`)))?.message).toMatch(
      /at most 100/,
    )
    expect(validateFiles([])?.message).toMatch(/at least one/)
  })
  it('knows which states are still running', () => {
    expect(isRunning({ state: 'resolving' } as never)).toBe(true)
    expect(isRunning({ state: 'done' } as never)).toBe(false)
    expect(isRunning(null)).toBe(false)
  })
})
