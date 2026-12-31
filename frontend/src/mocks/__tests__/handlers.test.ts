import { describe, expect, it } from 'vitest'
import { createMockFetch } from '../handlers'

const f = createMockFetch()
const auth = { headers: { Authorization: 'Bearer x' } }

describe('mock API', () => {
  it('requires auth on data endpoints', async () => {
    expect((await f('/api/me')).status).toBe(401)
    expect((await f('/api/auth/login?redirect_uri=http://x/callback')).status).toBe(200)
  })

  it.each([
    '/api/me',
    '/api/me/now-playing',
    '/api/stats/summary',
    '/api/stats/timeline?scale=week',
    '/api/stats/top/tracks',
    '/api/stats/top/artists',
    '/api/stats/top/albums',
    '/api/stats/top/genres',
    '/api/stats/recent',
    '/api/stats/rhythm',
    '/api/stats/calendar?year=2026',
    '/api/stats/streaks',
    '/api/stats/discoveries',
    '/api/stats/repeats',
    '/api/rewind/years',
    '/api/rewind?year=2026',
    '/api/leaderboard',
    '/api/users/search?q=a',
    '/api/artists/search?q=a',
    '/api/playlists',
  ])('answers %s', async (url) => {
    const res = await f(url, auth)
    expect(res.status).toBe(200)
    expect(await res.json()).toBeTruthy()
  })

  it('computes consistent summaries', async () => {
    const s = await (await f('/api/stats/summary', auth)).json()
    expect(s.plays).toBeGreaterThan(0)
    expect(s.unique_artists).toBeLessThanOrEqual(32)
    const top = await (await f('/api/stats/top/artists?limit=50', auth)).json()
    const sum = top.reduce((acc: number, a: { minutes: number }) => acc + a.minutes, 0)
    expect(Math.abs(sum - s.minutes)).toBeLessThan(5)
  })

  it('returns naive local timeline starts and every story kind it has data for', async () => {
    const tl = await (await f('/api/stats/timeline?scale=day', auth)).json()
    expect(tl.points[0].start).toMatch(/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$/)
    const rw = await (await f('/api/rewind?year=2026', auth)).json()
    expect(rw.slides[0].kind).toBe('intro')
    expect(rw.slides.at(-1).kind).toBe('outro')
  })

  it('serves an intro + outro story for empty periods', async () => {
    const rw = await (
      await f('/api/rewind?from=2001-01-01T00:00:00Z&to=2001-02-01T00:00:00Z', auth)
    ).json()
    expect(rw.slides.map((s: { kind: string }) => s.kind)).toEqual(['intro', 'outro'])
  })

  it('creates playlists and 404s unknown routes', async () => {
    const body = JSON.stringify({
      name: 'Test',
      mode: 'TOP',
      filtering: 'TOP',
      refreshEvery: 'WEEKLY',
      timespan_ms: 1e9,
      source: 'PERSONAL',
      with_user: [],
    })
    const preview = await (
      await f('/api/playlists/preview', { ...auth, method: 'POST', body })
    ).json()
    expect(preview.length).toBeGreaterThan(0)
    const created = await (await f('/api/playlists', { ...auth, method: 'POST', body })).json()
    expect(created.params.name).toBe('Test')
    expect((await f('/api/nope', auth)).status).toBe(404)
    expect((await f('/api/me/export', { ...auth, method: 'POST' })).status).toBe(202)
  })
})
