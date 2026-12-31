/**
 * Typed HTTP client for the Rewind API (see docs/API.md).
 * - Adds `Authorization: Bearer <jwt>` from localStorage.
 * - A 401 response clears the token and calls the registered unauthorized handler.
 * - The underlying fetch can be swapped (mock API, tests) with `setFetch`.
 */
import { tokenStorage } from './token'
import type {
  ArtistDetail,
  ArtistRef,
  AuthResponse,
  Calendar,
  CallbackRequest,
  Comparison,
  Discoveries,
  LeaderboardEntry,
  ListParams,
  LoginUrl,
  Me,
  MeUpdate,
  Message,
  NowPlaying,
  PlaylistOut,
  PlaylistParams,
  PublicProfile,
  PublicUser,
  RangeParams,
  RankedAlbum,
  RankedArtist,
  RankedGenre,
  RankedTrack,
  RecentPlay,
  RepeatDay,
  Rewind,
  RewindPeriods,
  Rhythm,
  Scale,
  Streaks,
  Summary,
  Timeline,
  TrackRef,
} from './types'

export const API_BASE = '/api'

export class ApiError extends Error {
  readonly status: number
  readonly detail: unknown

  constructor(status: number, detail: unknown) {
    super(typeof detail === 'string' ? detail : `Request failed with status ${status}`)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

type FetchLike = (input: string, init?: RequestInit) => Promise<Response>

let fetchImpl: FetchLike = (input, init) => fetch(input, init)
let unauthorizedHandler: (() => void) | null = null

/** Replace the transport (used by the mock API and tests). */
export function setFetch(impl: FetchLike): void {
  fetchImpl = impl
}

/** Called once per 401 response after the token has been cleared. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler
}

type QueryValue = string | number | boolean | null | undefined
type Query = Record<string, QueryValue>

export function buildUrl(path: string, query?: Query): string {
  const params = new URLSearchParams()
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value === undefined || value === null || value === '') continue
      params.append(key, String(value))
    }
  }
  const qs = params.toString()
  return `${API_BASE}${path}${qs ? `?${qs}` : ''}`
}

interface RequestOptions {
  query?: Query
  body?: unknown
  signal?: AbortSignal
}

export async function request<T>(
  method: 'GET' | 'POST' | 'PATCH' | 'DELETE',
  path: string,
  opts: RequestOptions = {},
): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  const token = tokenStorage.get()
  if (token) headers.Authorization = `Bearer ${token}`
  if (opts.body !== undefined) headers['Content-Type'] = 'application/json'

  const response = await fetchImpl(buildUrl(path, opts.query), {
    method,
    headers,
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    signal: opts.signal,
  })

  if (response.status === 401) {
    tokenStorage.clear()
    unauthorizedHandler?.()
  }

  if (!response.ok) {
    let detail: unknown = response.statusText
    try {
      const data = (await response.json()) as { detail?: unknown }
      detail = data.detail ?? data
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(response.status, detail)
  }

  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

const get = <T>(path: string, query?: Query) => request<T>('GET', path, { query })

// Range params use `from`/`to` keys; spread them into the query.
const q = (params?: object): Query => ({ ...(params as Query | undefined) })

export const api = {
  // auth
  login: (redirectUri: string) => get<LoginUrl>('/auth/login', { redirect_uri: redirectUri }),
  callback: (body: CallbackRequest) => request<AuthResponse>('POST', '/auth/callback', { body }),

  // me
  me: () => get<Me>('/me'),
  updateMe: (body: MeUpdate) => request<Me>('PATCH', '/me', { body }),
  exportData: () => request<Message>('POST', '/me/export'),
  deleteAccount: () => request<Message>('DELETE', '/me'),
  nowPlaying: () => get<NowPlaying>('/me/now-playing'),

  // stats
  summary: (p?: RangeParams) => get<Summary>('/stats/summary', q(p)),
  timeline: (p: RangeParams & { scale: Scale }) => get<Timeline>('/stats/timeline', q(p)),
  topTracks: (p?: ListParams) => get<RankedTrack[]>('/stats/top/tracks', q(p)),
  topArtists: (p?: ListParams) => get<RankedArtist[]>('/stats/top/artists', q(p)),
  topAlbums: (p?: ListParams) => get<RankedAlbum[]>('/stats/top/albums', q(p)),
  topGenres: (p?: ListParams) => get<RankedGenre[]>('/stats/top/genres', q(p)),
  recent: (p: { limit?: number; before?: string } = {}) => get<RecentPlay[]>('/stats/recent', p),
  rhythm: (p?: RangeParams) => get<Rhythm>('/stats/rhythm', q(p)),
  calendar: (p: { year: number; tz?: string }) => get<Calendar>('/stats/calendar', p),
  streaks: (p: { tz?: string } = {}) => get<Streaks>('/stats/streaks', p),
  discoveries: (p?: RangeParams & { limit?: number }) =>
    get<Discoveries>('/stats/discoveries', q(p)),
  repeats: (p?: RangeParams & { limit?: number }) => get<RepeatDay[]>('/stats/repeats', q(p)),
  artist: (id: string, p?: RangeParams) =>
    get<ArtistDetail>(`/stats/artists/${encodeURIComponent(id)}`, q(p)),

  // rewind
  rewindYears: () => get<RewindPeriods>('/rewind/years'),
  rewind: (p: { year?: number; from?: string; to?: string; tz?: string }) =>
    get<Rewind>('/rewind', p),

  // social
  leaderboard: (p?: RangeParams & { artist_id?: string; limit?: number }) =>
    get<LeaderboardEntry[]>('/leaderboard', q(p)),
  searchUsers: (query: string) => get<PublicUser[]>('/users/search', { q: query }),
  user: (id: string) => get<PublicProfile>(`/users/${encodeURIComponent(id)}`),
  compare: (id: string, p?: RangeParams) =>
    get<Comparison>(`/compare/${encodeURIComponent(id)}`, q(p)),
  searchArtists: (query: string) => get<ArtistRef[]>('/artists/search', { q: query }),

  // playlists
  playlists: () => get<PlaylistOut[]>('/playlists'),
  previewPlaylist: (body: PlaylistParams) =>
    request<TrackRef[]>('POST', '/playlists/preview', { body }),
  createPlaylist: (body: PlaylistParams) => request<PlaylistOut>('POST', '/playlists', { body }),
  refreshPlaylist: (id: number) => request<Message>('POST', `/playlists/${id}/refresh`),
  deletePlaylist: (id: number) => request<Message>('DELETE', `/playlists/${id}`),
}

export type Api = typeof api
