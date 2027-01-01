import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError, errorMessage, setFetch, setUnauthorizedHandler } from '../client'
import { tokenStorage } from '../token'

const json = (data: unknown, status = 200) =>
  new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json' } })

describe('api client', () => {
  beforeEach(() => localStorage.clear())
  afterEach(() => {
    setUnauthorizedHandler(null)
    setFetch(null)
  })

  /** Path + query of the n-th request the transport saw. */
  const target = (req: Request) => {
    const url = new URL(req.url)
    return url.pathname + url.search
  }

  it('sends the bearer token and query params, skipping empty ones', async () => {
    tokenStorage.set('jwt-123')
    const spy = vi.fn(async (_req: Request) => json([]))
    setFetch(spy)
    await api.topTracks({ from: '2026-01-01T00:00:00.000Z', to: null, limit: 5 })
    const req = spy.mock.calls[0]![0]
    expect(req.method).toBe('GET')
    expect(target(req)).toBe('/api/stats/top/tracks?from=2026-01-01T00%3A00%3A00.000Z&limit=5')
    expect(req.headers.get('Authorization')).toBe('Bearer jwt-123')
    expect(req.headers.get('Accept')).toBe('application/json')
  })

  it('encodes path parameters', async () => {
    const spy = vi.fn(async (_req: Request) => json({}))
    setFetch(spy)
    await api.artist('a/b c', { tz: 'Europe/Berlin' })
    expect(target(spy.mock.calls[0]![0])).toBe('/api/stats/artists/a%2Fb%20c?tz=Europe%2FBerlin')
  })

  it('serialises JSON bodies', async () => {
    const spy = vi.fn(async (_req: Request) => json({ report_weekly: true }))
    setFetch(spy)
    await api.updateMe({ report_weekly: true })
    const req = spy.mock.calls[0]![0]
    expect(req.method).toBe('PATCH')
    expect(await req.text()).toBe('{"report_weekly":true}')
    expect(req.headers.get('Content-Type')).toBe('application/json')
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

  it('turns FastAPI 422 validation errors into a readable ApiError', async () => {
    setFetch(async () =>
      json(
        {
          detail: [
            {
              loc: ['query', 'from'],
              msg: 'Value error, from must be before to',
              type: 'value_error',
            },
          ],
        },
        422,
      ),
    )
    const err = await api.summary({ from: 'b', to: 'a' }).catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect((err as ApiError).status).toBe(422)
    expect((err as ApiError).message).toBe('Value error, from must be before to')
    expect(errorMessage(err)).toBe('Value error, from must be before to')
    expect(Array.isArray((err as ApiError).detail)).toBe(true)
  })

  it('falls back to the status text for non-JSON error bodies', async () => {
    setFetch(
      async () =>
        new Response('<html>bad gateway</html>', { status: 502, statusText: 'Bad Gateway' }),
    )
    const err = await api.me().catch((e: unknown) => e)
    expect((err as ApiError).status).toBe(502)
    expect((err as ApiError).detail).toBe('Bad Gateway')
    expect((err as ApiError).code).toBeNull()
  })

  it('accepts 202 responses with a body', async () => {
    setFetch(async () => json({ message: 'queued' }, 202))
    await expect(api.exportData()).resolves.toEqual({ message: 'queued' })
  })
})
