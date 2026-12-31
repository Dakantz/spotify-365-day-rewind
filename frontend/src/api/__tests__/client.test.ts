import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError, buildUrl, setFetch, setUnauthorizedHandler } from '../client'
import { tokenStorage } from '../token'

const json = (data: unknown, status = 200) =>
  new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json' } })

describe('api client', () => {
  beforeEach(() => localStorage.clear())
  afterEach(() => {
    setUnauthorizedHandler(null)
    setFetch((i, init) => fetch(i, init))
  })

  it('builds URLs and skips empty params', () => {
    expect(buildUrl('/stats/summary', { from: 'a', to: undefined, scope: '', limit: 5 })).toBe(
      '/api/stats/summary?from=a&limit=5',
    )
    expect(buildUrl('/me')).toBe('/api/me')
  })

  it('sends the bearer token and query params', async () => {
    tokenStorage.set('jwt-123')
    const spy = vi.fn(async (_url: string, _init?: RequestInit) => json([]))
    setFetch(spy)
    await api.topTracks({ from: '2026-01-01T00:00:00.000Z', limit: 5 })
    const [url, init] = spy.mock.calls[0]!
    expect(url).toBe('/api/stats/top/tracks?from=2026-01-01T00%3A00%3A00.000Z&limit=5')
    expect((init?.headers as Record<string, string>).Authorization).toBe('Bearer jwt-123')
  })

  it('serialises JSON bodies', async () => {
    const spy = vi.fn(async (_url: string, _init?: RequestInit) => json({ report_weekly: true }))
    setFetch(spy)
    await api.updateMe({ report_weekly: true })
    const init = spy.mock.calls[0]![1]!
    expect(init.method).toBe('PATCH')
    expect(init.body).toBe('{"report_weekly":true}')
    expect((init.headers as Record<string, string>)['Content-Type']).toBe('application/json')
  })

  it('clears the token and notifies on 401', async () => {
    tokenStorage.set('expired')
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    setFetch(async () => json({ detail: 'Not authenticated' }, 401))
    await expect(api.me()).rejects.toMatchObject({ status: 401, detail: 'Not authenticated' })
    expect(tokenStorage.get()).toBeNull()
    expect(handler).toHaveBeenCalledOnce()
  })

  it('raises ApiError with detail for other errors', async () => {
    setFetch(async () => json({ detail: 'Playlist not active' }, 409))
    const err = await api.refreshPlaylist(3).catch((e) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err.status).toBe(409)
    expect(err.message).toBe('Playlist not active')
  })

  it('accepts 202 responses with a body', async () => {
    setFetch(async () => json({ message: 'queued' }, 202))
    await expect(api.exportData()).resolves.toEqual({ message: 'queued' })
  })
})
