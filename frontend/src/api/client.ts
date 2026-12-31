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
  ImportStatus,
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
  /** machine-readable error code, e.g. `spotify_unavailable` / `spotify_auth` */
  readonly code: string | null

  constructor(status: number, detail: unknown, code: string | null = null) {
    super(typeof detail === 'string' ? detail : `Request failed with status ${status}`)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
    this.code = code
  }
}

/** Spotify outage / auth problem reported by the backend as 502/503 with a `spotify_*` code. */
export function isSpotifyError(error: unknown): error is ApiError {
  return error instanceof ApiError && !!error.code?.startsWith('spotify')
}

export const isNotFound = (error: unknown): boolean =>
  error instanceof ApiError && error.status === 404

/** A sentence for the user, preferring the server's own explanation when it gave one. */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (isSpotifyError(error) && typeof error.detail === 'string') return error.detail
    if (error.status === 404) return 'We could not find that.'
    if (error.status >= 500) return 'The server had a hiccup. Give it another go.'
    if (typeof error.detail === 'string') return error.detail
  }
  if (error instanceof TypeError) return 'Could not reach the server. Check your connection.'
  return error instanceof Error ? error.message : 'Please try again in a moment.'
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

async function toApiError(response: Response): Promise<ApiError> {
  let detail: unknown = response.statusText
  let code: string | null = null
  try {
    const data = (await response.json()) as { detail?: unknown; code?: unknown }
    detail = data.detail ?? data
    if (typeof data.code === 'string') code = data.code
  } catch {
    /* non-JSON error body */
  }
  return new ApiError(response.status, detail, code)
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

  if (!response.ok) throw await toApiError(response)

  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

const get = <T>(path: string, query?: Query) => request<T>('GET', path, { query })

// ---- uploads (multipart with progress) --------------------------------------

export interface UploadProgress {
  loaded: number
  total: number
}

export interface UploadRequest {
  url: string
  form: FormData
  headers: Record<string, string>
  onProgress?: (p: UploadProgress) => void
  signal?: AbortSignal
}

export interface UploadResponse {
  status: number
  body: string
}

type Uploader = (req: UploadRequest) => Promise<UploadResponse>

/** XHR, because fetch cannot report upload progress. */
export const xhrUploader: Uploader = (req) =>
  new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', req.url)
    for (const [k, v] of Object.entries(req.headers)) xhr.setRequestHeader(k, v)
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) req.onProgress?.({ loaded: e.loaded, total: e.total })
    }
    xhr.onload = () => resolve({ status: xhr.status, body: xhr.responseText })
    xhr.onerror = () => reject(new TypeError('Network error during upload'))
    xhr.onabort = () => reject(new DOMException('Upload cancelled', 'AbortError'))
    req.signal?.addEventListener('abort', () => xhr.abort())
    xhr.send(req.form)
  })

let uploaderImpl: Uploader = xhrUploader

/** Replace the upload transport (mock API, tests). */
export function setUploader(impl: Uploader): void {
  uploaderImpl = impl
}

export async function upload<T>(
  path: string,
  form: FormData,
  opts: { onProgress?: (p: UploadProgress) => void; signal?: AbortSignal } = {},
): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  const token = tokenStorage.get()
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await uploaderImpl({ url: buildUrl(path), form, headers, ...opts })
  if (res.status === 401) {
    tokenStorage.clear()
    unauthorizedHandler?.()
  }
  let data: unknown = null
  try {
    data = res.body ? JSON.parse(res.body) : null
  } catch {
    /* non-JSON body */
  }
  if (res.status < 200 || res.status >= 300) {
    const body = (data ?? {}) as { detail?: unknown; code?: unknown }
    throw new ApiError(
      res.status,
      body.detail ?? `Upload failed with status ${res.status}`,
      typeof body.code === 'string' ? body.code : null,
    )
  }
  return data as T
}

/** Upload limits enforced by the backend (POST /me/imports). */
export const IMPORT_LIMITS = { maxFiles: 100, maxBytes: 300 * 1024 * 1024 } as const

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

  // full-history import
  imports: () => get<ImportStatus[]>('/me/imports'),
  importStatus: (id: string) => get<ImportStatus>(`/me/imports/${encodeURIComponent(id)}`),
  startImport: (
    files: File[],
    opts: { onProgress?: (p: UploadProgress) => void; signal?: AbortSignal } = {},
  ) => {
    const form = new FormData()
    for (const f of files) form.append('files', f, f.name)
    return upload<ImportStatus>('/me/imports', form, opts)
  },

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
