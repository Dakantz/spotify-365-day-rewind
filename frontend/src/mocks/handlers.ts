/**
 * Mock API router: a fetch-compatible function that answers every operation of the OpenAPI
 * spec from in-memory fixtures. Enabled with VITE_MOCK=1 (see src/mocks/index.ts).
 */
import type {
  ApiPath,
  Comparison,
  JsonBody,
  LeaderboardEntry,
  MeUpdate,
  PlaylistOut,
  PlaylistParams,
  PublicProfile,
  RecentPlay,
  Scale,
  SuccessJson,
  paths,
} from '@/api/types'
import { artists, me, mePublic, toArtistRef, toTrackRef, tracks, users } from './catalog'
import { generateHistory } from './history'
import { createRng, hashString } from '@/utils/random'
import { buildRewind } from './rewind'
import { createImport, getImport, listImports } from './imports'
import { HttpError, json } from './http'
import type { UploadRequest, UploadResponse } from '@/api/client'
import { Stats, type Range } from './stats'

const DAY = 86_400_000
const history = generateHistory()
const stats = new Stats(history)
me.first_play = new Date(stats.firstPlay).toISOString()
me.total_plays = history.length

const playlists: PlaylistOut[] = [
  {
    id: 1,
    uri: 'spotify:playlist:mock1',
    url: 'https://open.spotify.com/playlist/mock1',
    params: {
      name: 'My month on repeat',
      mode: 'TOP',
      filtering: 'TOP',
      refreshEvery: 'WEEKLY',
      timespan_ms: 28 * DAY,
      source: 'PERSONAL',
      description: 'Your 30 most played tracks of the last 4 weeks.',
      with_user: [],
    },
    created: new Date(Date.now() - 90 * DAY).toISOString(),
    last_update: new Date(Date.now() - 2 * DAY).toISOString(),
    active: true,
  },
  {
    id: 2,
    uri: 'spotify:playlist:mock2',
    url: 'https://open.spotify.com/playlist/mock2',
    params: {
      name: 'Blend with Noor',
      mode: 'COLLABORATIVE',
      filtering: 'TOP_CHILL',
      refreshEvery: 'NEVER',
      timespan_ms: 182 * DAY,
      source: 'PERSONAL',
      description: null,
      with_user: [users[0]!.id],
    },
    created: new Date(Date.now() - 200 * DAY).toISOString(),
    last_update: new Date(Date.now() - 200 * DAY).toISOString(),
    active: false,
  },
]

const state = { loggedIn: true, deleted: false }

function rangeOf(q: URLSearchParams): Range {
  const to = q.get('to') ? Date.parse(q.get('to')!) : Date.now()
  const from = q.get('from') ? Date.parse(q.get('from')!) : to - 28 * DAY
  return { from, to }
}

const scopeFactor = (q: URLSearchParams) => (q.get('scope') === 'global' ? 37 : 1)

function paginate<T>(items: T[], q: URLSearchParams): T[] {
  const limit = Math.min(50, Number(q.get('limit') ?? 10))
  const offset = Number(q.get('offset') ?? 0)
  return items.slice(offset, offset + limit)
}

function recent(q: URLSearchParams): RecentPlay[] {
  const before = q.get('before') ? Date.parse(q.get('before')!) : Date.now() + 1
  const limit = Math.min(50, Number(q.get('limit') ?? 20))
  const out: RecentPlay[] = []
  for (let i = history.length - 1; i >= 0 && out.length < limit; i--) {
    const t = history.times[i] ?? 0
    if (t >= before) continue
    out.push({
      played_at: new Date(t).toISOString(),
      track: toTrackRef(tracks[history.trackIdx[i] ?? 0]!),
    })
  }
  return out
}

function userMinutes(userId: string): Map<string, number> {
  const rng = createRng(hashString(userId))
  const map = new Map<string, number>()
  artists.forEach((a) => {
    if (rng() < 0.55) map.set(a.id, Math.round(rng() * rng() * 900))
  })
  return map
}

function compare(otherId: string, r: Range): Comparison {
  const other = users.find((u) => u.id === otherId)
  if (!other) throw new HttpError(404, 'User not found')
  const mine = new Map(stats.topArtists(r).map((a) => [a.artist.id, a.minutes]))
  const theirs = userMinutes(otherId)
  const shared = artists
    .filter((a) => (mine.get(a.id) ?? 0) > 0 && (theirs.get(a.id) ?? 0) > 0)
    .map((a) => ({
      artist: toArtistRef(a),
      my_minutes: mine.get(a.id) ?? 0,
      their_minutes: theirs.get(a.id) ?? 0,
    }))
    .sort((a, b) => b.my_minutes + b.their_minutes - (a.my_minutes + a.their_minutes))
  const onlyMe = artists
    .filter((a) => (mine.get(a.id) ?? 0) > 0 && !theirs.has(a.id))
    .map(toArtistRef)
  const onlyThem = artists.filter((a) => !mine.has(a.id) && theirs.has(a.id)).map(toArtistRef)
  const sharedIds = new Set(shared.map((s) => s.artist.id))
  const sharedTracks = stats
    .topTracks(r)
    .filter((t) => sharedIds.has(t.track.artist_id))
    .slice(0, 8)
    .map((t, i) => ({ ...t, rank: i + 1, minutes: Math.round(t.minutes * 1.8) }))
  const union = new Set([...mine.keys(), ...theirs.keys()]).size || 1
  return {
    me: mePublic,
    other: { id: other.id, name: other.name, image_url: other.image_url },
    match: Math.min(99, Math.round((shared.length / union) * 100 + 18)),
    shared_artists: shared.slice(0, 12),
    shared_tracks: sharedTracks,
    only_me: onlyMe.slice(0, 8),
    only_them: onlyThem.slice(0, 8),
  }
}

function leaderboard(q: URLSearchParams): LeaderboardEntry[] {
  const r = rangeOf(q)
  const artistId = q.get('artist_id')
  const days = Math.max(1, (r.to - r.from) / DAY)
  const myTotals = artistId
    ? (() => {
        const d = stats.artistDetail(artistId, r)
        return { plays: d?.plays ?? 0, minutes: d?.minutes ?? 0 }
      })()
    : stats.totals(r)
  const rows = users.map((u) => {
    const rng = createRng(hashString(u.id + (artistId ?? '')))
    const perDay = (artistId ? 6 : 70) * (0.3 + rng() * 1.6)
    const minutes = Math.round(perDay * days)
    return {
      user: { id: u.id, name: u.name, image_url: u.image_url },
      minutes,
      plays: Math.round(minutes / 3.4),
      is_me: false,
    }
  })
  if (me.allow_public_display) rows.push({ user: mePublic, ...myTotals, is_me: true })
  return rows
    .sort((a, b) => b.minutes - a.minutes)
    .slice(0, Number(q.get('limit') ?? 25))
    .map((row, i) => ({ rank: i + 1, ...row }))
}

function profile(id: string): PublicProfile {
  const r = { from: Date.now() - 30 * DAY, to: Date.now() }
  if (id === me.id) {
    return {
      user: mePublic,
      top_artists: stats.topArtists(r).slice(0, 8),
      top_tracks: stats.topTracks(r).slice(0, 8),
      recent: recent(new URLSearchParams('limit=6')),
      minutes_30d: stats.totals(r).minutes,
    }
  }
  const user = users.find((u) => u.id === id)
  if (!user) throw new HttpError(404, 'Not found')
  const minutes = userMinutes(id)
  const ranked = artists
    .filter((a) => minutes.has(a.id))
    .sort((a, b) => (minutes.get(b.id) ?? 0) - (minutes.get(a.id) ?? 0))
  const topArtists = ranked.slice(0, 8).map((a, i) => ({
    rank: i + 1,
    artist: toArtistRef(a),
    minutes: minutes.get(a.id) ?? 0,
    plays: Math.round((minutes.get(a.id) ?? 0) / 3.5),
  }))
  const topTracks = ranked.slice(0, 8).map((a, i) => {
    const track = tracks.find((t) => t.artist_id === a.id)!
    const plays = Math.max(1, Math.round((minutes.get(a.id) ?? 0) / 9))
    return { rank: i + 1, track: toTrackRef(track), plays, minutes: Math.round(plays * 3.4) }
  })
  return {
    user: { id: user.id, name: user.name, image_url: user.image_url },
    top_artists: topArtists,
    top_tracks: topTracks,
    recent: topTracks.slice(0, 5).map((t, i) => ({
      played_at: new Date(Date.now() - (i + 1) * 47 * 60_000).toISOString(),
      track: t.track,
    })),
    minutes_30d: [...minutes.values()].reduce((a, b) => a + b, 0),
  }
}

function previewPlaylist(p: PlaylistParams) {
  const r = { from: Date.now() - p.timespan_ms, to: Date.now() }
  let list = stats.topTracks(r, p.source === 'GLOBAL' ? 37 : 1).map((t) => t.track)
  if (p.mode === 'REDISCOVER') {
    const recentIds = new Set(list.map((t) => t.id))
    list = stats
      .topTracks({ from: 0, to: Date.now() - p.timespan_ms })
      .map((t) => t.track)
      .filter((t) => !recentIds.has(t.id))
  } else if (p.mode === 'RECOMMENDATIONS') {
    const known = new Set(list.map((t) => t.id))
    list = tracks.filter((t) => !known.has(t.id)).map(toTrackRef)
  } else if (p.mode === 'COLLABORATIVE') {
    const friendArtists = new Set(p.with_user.flatMap((u) => [...userMinutes(u).keys()]))
    list = [...list.filter((t) => friendArtists.has(t.artist_id)), ...list]
  }
  if (p.filtering === 'TOP_UPBEAT') list = list.filter((t) => t.duration_ms < 230_000)
  if (p.filtering === 'TOP_CHILL') list = list.filter((t) => t.duration_ms >= 200_000)
  return [...new Map(list.map((t) => [t.id, t])).values()].slice(0, 30)
}

// ---- typed route table -----------------------------------------------------------
// One handler per operation in the OpenAPI spec, keyed "METHOD /api/path/{param}".
// A handler's return value must match the operation's 2xx schema, and a missing or
// unknown route is a compile error, so the mock cannot drift from the spec.

type Method = 'get' | 'post' | 'patch' | 'delete'
type OperationAt<P extends ApiPath, M extends Method> = NonNullable<paths[P][M]>

export type RouteKey = {
  [P in ApiPath]: {
    [M in Method]: [OperationAt<P, M>] extends [never] ? never : `${Uppercase<M>} ${P}`
  }[Method]
}[ApiPath]

type OperationOf<K extends RouteKey> = K extends `${infer M} ${infer P extends ApiPath}`
  ? OperationAt<P, Lowercase<M> & Method>
  : never

type PathParamsOf<K extends RouteKey> =
  OperationOf<K> extends { parameters: { path: infer P extends object } }
    ? { [Name in keyof P]: string }
    : Record<string, never>

export interface RouteContext<K extends RouteKey> {
  q: URLSearchParams
  /** decoded path parameters (raw strings; the route pattern guarantees presence) */
  path: PathParamsOf<K>
  body: JsonBody<OperationOf<K>>
  request: Request
}

export type RouteResponse<K extends RouteKey> = SuccessJson<OperationOf<K>>

type Routes = {
  [K in RouteKey]: (ctx: RouteContext<K>) => RouteResponse<K> | Promise<RouteResponse<K>>
}

/** Routes whose success status is 202 – must list exactly the operations declaring a 202. */
type AcceptedKey = {
  [K in RouteKey]: 202 extends keyof OperationOf<K>['responses'] ? K : never
}[RouteKey]
const ACCEPTED: Record<AcceptedKey, true> = {
  'DELETE /api/me': true,
  'POST /api/me/export': true,
  'POST /api/me/imports': true,
}

const SCALES: readonly Scale[] = ['hour', 'day', 'week', 'month']

function applyMePatch(patch: MeUpdate): void {
  Object.assign(me, patch)
}

const routes: Routes = {
  'GET /api/health': () => ({ status: 'ok' }),
  'GET /api/auth/login': ({ q }) => {
    const stateToken = `mock-${Math.random().toString(36).slice(2, 10)}`
    const redirect = q.get('redirect_uri') ?? `${location.origin}/callback`
    return { url: `${redirect}?code=mock-code&state=${stateToken}`, state: stateToken }
  },
  'POST /api/auth/callback': ({ body }) => {
    if (!body?.code) throw new HttpError(422, 'code missing')
    state.loggedIn = true
    return { token: 'mock.jwt.token', user: me }
  },
  'GET /api/me': () => me,
  'PATCH /api/me': ({ body }) => {
    applyMePatch(body)
    return me
  },
  'DELETE /api/me': () => ({ message: 'Account deletion queued.' }),
  'POST /api/me/export': () => ({
    message: 'Export queued — you will receive an email with a zip file.',
  }),
  'GET /api/me/now-playing': () => {
    const last = recent(new URLSearchParams('limit=1'))[0]
    return { is_playing: true, track: last?.track ?? null, progress_ms: 74_000 }
  },
  'GET /api/me/imports': () => listImports(),
  'POST /api/me/imports': async ({ request }) => {
    const form = await request.formData()
    const files = form.getAll('files').filter((f): f is File => typeof f !== 'string')
    return createImport(files.map((f) => ({ name: f.name, size: f.size })))
  },
  'GET /api/me/imports/{import_id}': ({ path }) => getImport(path.import_id),

  'GET /api/stats/summary': ({ q }) => stats.summary(rangeOf(q), scopeFactor(q)),
  'GET /api/stats/timeline': ({ q }) =>
    stats.timeline(rangeOf(q), SCALES.find((s) => s === q.get('scale')) ?? 'day', scopeFactor(q)),
  'GET /api/stats/top/tracks': ({ q }) => paginate(stats.topTracks(rangeOf(q), scopeFactor(q)), q),
  'GET /api/stats/top/artists': ({ q }) =>
    paginate(stats.topArtists(rangeOf(q), scopeFactor(q)), q),
  'GET /api/stats/top/albums': ({ q }) => paginate(stats.topAlbums(rangeOf(q), scopeFactor(q)), q),
  'GET /api/stats/top/genres': ({ q }) => paginate(stats.topGenres(rangeOf(q), scopeFactor(q)), q),
  'GET /api/stats/recent': ({ q }) => recent(q),
  'GET /api/stats/rhythm': ({ q }) =>
    stats.rhythm(rangeOf(q), q.get('tz') ?? 'UTC', scopeFactor(q)),
  'GET /api/stats/calendar': ({ q }) =>
    stats.calendar(Number(q.get('year') ?? new Date().getFullYear())),
  'GET /api/stats/streaks': () => stats.streaks(),
  'GET /api/stats/discoveries': ({ q }) =>
    stats.discoveries(rangeOf(q), Number(q.get('limit') ?? 10)),
  'GET /api/stats/repeats': ({ q }) => stats.repeats(rangeOf(q), Number(q.get('limit') ?? 10)),
  'GET /api/stats/artists/{artist_id}': ({ q, path }) => {
    const detail = stats.artistDetail(path.artist_id, rangeOf(q))
    if (!detail) throw new HttpError(404, 'Artist not found')
    return detail
  },

  'GET /api/rewind/years': () => {
    const years: number[] = []
    for (let y = new Date().getFullYear(); y >= new Date(stats.firstPlay).getFullYear(); y--)
      years.push(y)
    return { years }
  },
  'GET /api/rewind': ({ q }) => {
    const year = q.get('year')
    if (year) {
      const y = Number(year)
      return buildRewind(
        stats,
        { from: new Date(y, 0, 1).getTime(), to: new Date(y + 1, 0, 1).getTime() },
        `Your ${y} on repeat`,
      )
    }
    return buildRewind(stats, rangeOf(q), 'Your last 30 days')
  },

  'GET /api/leaderboard': ({ q }) => leaderboard(q),
  'GET /api/users/search': ({ q }) => {
    const term = (q.get('q') ?? '').toLowerCase()
    return users
      .filter((u) => u.name.toLowerCase().includes(term))
      .map((u) => ({ id: u.id, name: u.name, image_url: u.image_url }))
  },
  'GET /api/users/{spotify_id}': ({ path }) => profile(path.spotify_id),
  'GET /api/compare/{spotify_id}': ({ q, path }) => compare(path.spotify_id, rangeOf(q)),
  'GET /api/artists/search': ({ q }) => {
    const term = (q.get('q') ?? '').toLowerCase()
    return artists
      .filter((a) => a.name.toLowerCase().includes(term))
      .slice(0, 10)
      .map(toArtistRef)
  },

  'GET /api/playlists': () => playlists,
  'POST /api/playlists/preview': ({ body }) => previewPlaylist(body),
  'POST /api/playlists': ({ body }) => {
    if (!body?.name) throw new HttpError(422, 'name required')
    const id = Math.max(0, ...playlists.map((p) => p.id)) + 1
    const created: PlaylistOut = {
      id,
      uri: `spotify:playlist:mock${id}`,
      url: `https://open.spotify.com/playlist/mock${id}`,
      params: { ...body, description: body.description ?? null },
      created: new Date().toISOString(),
      last_update: new Date().toISOString(),
      active: body.refreshEvery !== 'NEVER',
    }
    playlists.unshift(created)
    return created
  },
  'POST /api/playlists/{playlist_id}/refresh': ({ path }) => {
    const p = playlists.find((x) => x.id === Number(path.playlist_id))
    if (!p) throw new HttpError(404, 'Playlist not found')
    p.last_update = new Date().toISOString()
    return { message: 'Refresh queued' }
  },
  'DELETE /api/playlists/{playlist_id}': ({ path }) => {
    const p = playlists.find((x) => x.id === Number(path.playlist_id))
    if (!p) throw new HttpError(404, 'Playlist not found')
    p.active = false
    return { message: 'Auto-refresh stopped' }
  },
}

// ---- dispatch -------------------------------------------------------------------

/** What the dispatcher sees once the per-route typing has done its job. */
type RawHandler = (ctx: {
  q: URLSearchParams
  path: Record<string, string>
  body: unknown
  request: Request
}) => unknown

interface CompiledRoute {
  key: string
  method: string
  pattern: RegExp
  names: string[]
  handler: RawHandler
}

const isAccepted = (key: string): boolean => Object.hasOwn(ACCEPTED, key)

const compiled: CompiledRoute[] = Object.entries(routes).map(([key, handler]) => {
  const [method = '', template = ''] = key.split(' ')
  const names: string[] = []
  const source = template.replace(/\{(\w+)\}/g, (_, name: string) => {
    names.push(name)
    return '([^/]+)'
  })
  // Transport boundary: each handler is typed for its own route; the dispatcher calls it
  // with the params its pattern extracted and the request's JSON body.
  return { key, method, pattern: new RegExp(`^${source}$`), names, handler: handler as RawHandler }
})

async function readJson(request: Request): Promise<unknown> {
  if (!request.headers.get('Content-Type')?.includes('application/json')) return undefined
  const text = await request.text()
  return text ? JSON.parse(text) : undefined
}

export interface MockOptions {
  latency?: number
}

/** A `fetch` replacement (see `setFetch`) that answers every operation from fixtures. */
export function createMockFetch(opts: MockOptions = {}) {
  return async (request: Request): Promise<Response> => {
    // origin-agnostic: only the path and query matter
    const url = new URL(request.url, 'http://mock.local')
    const path = url.pathname
    const method = request.method.toUpperCase()
    if (opts.latency) await new Promise((r) => setTimeout(r, opts.latency! * (0.5 + Math.random())))

    const isAuthRoute = path.startsWith('/api/auth/') || path === '/api/health'
    if (!isAuthRoute && !request.headers.get('Authorization'))
      return json(new HttpError(401, 'Not authenticated').body(), 401)
    // e2e hook: localStorage "rewind.mock.fail" = "500" simulates a broken API for stats
    if (failMode() === '500' && /^\/api\/(stats|rewind)\//.test(path))
      return json({ detail: 'Internal Server Error' }, 500)

    for (const route of compiled) {
      if (route.method !== method) continue
      const match = route.pattern.exec(path)
      if (!match) continue
      const params = Object.fromEntries(
        route.names.map((name, i) => [name, decodeURIComponent(match[i + 1] ?? '')]),
      )
      try {
        const body = await readJson(request)
        const data = await route.handler({ q: url.searchParams, path: params, body, request })
        return json(data, isAccepted(route.key) ? 202 : 200)
      } catch (err) {
        if (err instanceof HttpError) return json(err.body(), err.status)
        return json({ detail: String(err) }, 500)
      }
    }
    return json(new HttpError(404, 'Not Found').body(), 404)
  }
}

function failMode(): string | null {
  try {
    return globalThis.localStorage?.getItem('rewind.mock.fail') ?? null
  } catch {
    return null
  }
}

/**
 * Upload transport for the mock API: fakes upload progress, then sends the form through the
 * mock fetch as POST /api/me/imports.
 */
export function createMockUploader(opts: { durationMs?: number } = {}) {
  const duration = opts.durationMs ?? 1200
  const mockFetch = createMockFetch()
  return async (req: UploadRequest): Promise<UploadResponse> => {
    const files = req.form.getAll('files').filter((f): f is File => typeof f !== 'string')
    const total = Math.max(
      1,
      files.reduce((a, f) => a + f.size, 0),
    )
    const steps = 12
    for (let i = 1; i <= steps; i++) {
      if (req.signal?.aborted) throw new DOMException('Upload cancelled', 'AbortError')
      await new Promise((r) => setTimeout(r, duration / steps))
      req.onProgress?.({ loaded: Math.round((total * i) / steps), total })
    }
    const res = await mockFetch(
      new Request(new URL(req.url, 'http://mock.local'), {
        method: 'POST',
        headers: req.headers,
        body: req.form,
      }),
    )
    return { status: res.status, body: await res.text() }
  }
}
