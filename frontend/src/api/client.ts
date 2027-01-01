/**
 * Typed HTTP client for the Rewind API, built on openapi-fetch and the generated schema.
 * - Paths, params, bodies and responses are checked against `openapi.json` at compile time.
 *   Generated paths carry the `/api` prefix; requests go to the page's own origin
 *   (the Vite dev server / nginx proxy `/api` to the backend).
 * - Adds `Authorization: Bearer <jwt>` from localStorage; a 401 clears the token and calls the
 *   registered unauthorized handler.
 * - Non-2xx responses are thrown as `ApiError`.
 * - The transport can be swapped (mock API, tests) with `setFetch` / `setUploader`.
 */
import createClient, { type Middleware } from 'openapi-fetch'
import { tokenStorage } from './token'
import type {
  ApiPath,
  ArtistDetailParams,
  CalendarParams,
  CallbackRequest,
  CompareParams,
  DiscoveriesParams,
  ErrorResponse,
  LeaderboardParams,
  ListParams,
  MeUpdate,
  PlaylistParams,
  ProfileParams,
  RangeParams,
  RecentParams,
  RepeatsParams,
  ResponseOf,
  RewindParams,
  StreaksParams,
  TimelineParams,
  ValidationError,
  paths,
} from './types'

// ---- errors ------------------------------------------------------------------

/** `detail` of an error response: a sentence (`ErrorResponse`) or FastAPI's 422 list. */
export type ApiErrorDetail = ErrorResponse['detail'] | ValidationError[]

export class ApiError extends Error {
  readonly status: number
  readonly detail: ApiErrorDetail
  /** machine-readable error code, e.g. `spotify_unavailable` / `spotify_auth` */
  readonly code: string | null

  constructor(status: number, detail: ApiErrorDetail, code: string | null = null) {
    super(detailText(detail) ?? `Request failed with status ${status}`)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
    this.code = code
  }
}

/** The human-readable part of a detail: the sentence, or the first validation message. */
function detailText(detail: ApiErrorDetail): string | null {
  if (typeof detail === 'string') return detail || null
  return detail[0]?.msg ?? null
}

const isRecord = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null

const isValidationError = (v: unknown): v is ValidationError =>
  isRecord(v) && typeof v.msg === 'string' && typeof v.type === 'string' && Array.isArray(v.loc)

/**
 * Builds an ApiError from whatever the server sent. The body is `unknown` on purpose:
 * undeclared statuses (500, proxies) may send anything, so it is checked, not trusted.
 */
function toApiError(status: number, body: unknown, statusText = ''): ApiError {
  const fallback = statusText || `Request failed with status ${status}`
  if (!isRecord(body)) return new ApiError(status, fallback)
  const code = typeof body.code === 'string' ? body.code : null
  if (typeof body.detail === 'string') return new ApiError(status, body.detail, code)
  const errors = Array.isArray(body.detail) ? body.detail.filter(isValidationError) : []
  return new ApiError(status, errors.length ? errors : fallback, code)
}

/** Spotify outage / auth problem reported by the backend as 502/503 with a `spotify_*` code. */
export function isSpotifyError(error: unknown): error is ApiError {
  return error instanceof ApiError && !!error.code?.startsWith('spotify')
}

export const isNotFound = (error: unknown): boolean =>
  error instanceof ApiError && error.status === 404

/**
 * A sentence for the user, preferring the server's own explanation when it gave one
 * (for a 422 that is the first validation message).
 */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const text = detailText(error.detail)
    if (isSpotifyError(error) && text) return text
    if (error.status === 404) return 'We could not find that.'
    if (error.status >= 500) return 'The server had a hiccup. Give it another go.'
    if (text) return text
    if (error.status === 422) return 'Please check your input and try again.'
  }
  if (error instanceof TypeError) return 'Could not reach the server. Check your connection.'
  return error instanceof Error ? error.message : 'Please try again in a moment.'
}

// ---- transport ---------------------------------------------------------------

/** What openapi-fetch calls: a fully built `Request` in, a `Response` out. */
export type FetchLike = (request: Request) => Promise<Response>

const networkFetch: FetchLike = (request) => globalThis.fetch(request)

let fetchImpl: FetchLike = networkFetch
let unauthorizedHandler: (() => void) | null = null

/** Replace the transport (used by the mock API and tests); `null` restores the network. */
export function setFetch(impl: FetchLike | null): void {
  fetchImpl = impl ?? networkFetch
}

/** Called once per 401 response after the token has been cleared. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler
}

function onUnauthorized(): void {
  tokenStorage.clear()
  unauthorizedHandler?.()
}

function authHeaders(): Record<string, string> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  const token = tokenStorage.get()
  if (token) headers.Authorization = `Bearer ${token}`
  return headers
}

/** Query strings: skip `undefined`/`null`/empty values, repeat keys for arrays. */
function serializeQuery(query: Record<string, unknown>): string {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    for (const item of Array.isArray(value) ? value : [value]) {
      if (item === undefined || item === null || item === '') continue
      params.append(key, String(item))
    }
  }
  return params.toString()
}

const authMiddleware: Middleware = {
  onRequest({ request }) {
    for (const [name, value] of Object.entries(authHeaders())) request.headers.set(name, value)
    return request
  },
  onResponse({ response }) {
    if (response.status === 401) onUnauthorized()
  },
}

/** The typed openapi-fetch client. Prefer the `api` facade below in app code. */
export const client = createClient<paths>({
  // Same origin. `Request` needs an absolute URL outside the browser (unit tests).
  baseUrl: globalThis.location?.origin ?? '',
  fetch: (request) => fetchImpl(request),
  querySerializer: serializeQuery,
})
client.use(authMiddleware)

interface ApiResult<T> {
  data?: T
  error?: unknown
  response: Response
}

/** Resolves to the typed 2xx body or throws an `ApiError`. */
async function unwrap<T>(pending: Promise<ApiResult<T>>): Promise<T> {
  const { data, error, response } = await pending
  if (!response.ok) throw toApiError(response.status, error, response.statusText)
  if (data === undefined) throw new ApiError(response.status, 'The server sent an empty response.')
  return data
}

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

export type Uploader = (req: UploadRequest) => Promise<UploadResponse>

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

/** The multipart endpoint, sent through the uploader (not openapi-fetch) for progress events. */
export const IMPORTS_PATH = '/api/me/imports' satisfies ApiPath
/** `createImport`'s declared 202 body. */
export type CreateImportResult = ResponseOf<'createImport'>

export interface UploadOptions {
  onProgress?: (p: UploadProgress) => void
  signal?: AbortSignal
}

async function uploadImport(files: File[], opts: UploadOptions = {}): Promise<CreateImportResult> {
  const form = new FormData()
  for (const f of files) form.append('files', f, f.name)
  const res = await uploaderImpl({ url: IMPORTS_PATH, form, headers: authHeaders(), ...opts })
  if (res.status === 401) onUnauthorized()
  let data: unknown = null
  try {
    data = res.body ? JSON.parse(res.body) : null
  } catch {
    /* non-JSON body */
  }
  if (res.status < 200 || res.status >= 300)
    throw toApiError(res.status, data, `Upload failed with status ${res.status}`)
  if (data === null) throw new ApiError(res.status, 'The server sent an empty response.')
  // Transport boundary: a 2xx from this endpoint carries the declared 202 schema.
  return data as CreateImportResult
}

/** Upload limits enforced by the backend (POST /me/imports). */
export const IMPORT_LIMITS = { maxFiles: 100, maxBytes: 300 * 1024 * 1024 } as const

// ---- facade --------------------------------------------------------------------

const path = <T>(params: T) => ({ params: { path: params } })

export const api = {
  // auth
  login: (redirectUri: string) =>
    unwrap(client.GET('/api/auth/login', { params: { query: { redirect_uri: redirectUri } } })),
  callback: (body: CallbackRequest) => unwrap(client.POST('/api/auth/callback', { body })),

  // me
  me: () => unwrap(client.GET('/api/me')),
  updateMe: (body: MeUpdate) => unwrap(client.PATCH('/api/me', { body })),
  exportData: () => unwrap(client.POST('/api/me/export')),
  deleteAccount: () => unwrap(client.DELETE('/api/me')),
  nowPlaying: () => unwrap(client.GET('/api/me/now-playing')),

  // full-history import
  imports: () => unwrap(client.GET('/api/me/imports')),
  importStatus: (id: string) =>
    unwrap(client.GET('/api/me/imports/{import_id}', path({ import_id: id }))),
  startImport: uploadImport,

  // stats
  summary: (query?: RangeParams) => unwrap(client.GET('/api/stats/summary', { params: { query } })),
  timeline: (query: TimelineParams) =>
    unwrap(client.GET('/api/stats/timeline', { params: { query } })),
  topTracks: (query?: ListParams) =>
    unwrap(client.GET('/api/stats/top/tracks', { params: { query } })),
  topArtists: (query?: ListParams) =>
    unwrap(client.GET('/api/stats/top/artists', { params: { query } })),
  topAlbums: (query?: ListParams) =>
    unwrap(client.GET('/api/stats/top/albums', { params: { query } })),
  topGenres: (query?: ListParams) =>
    unwrap(client.GET('/api/stats/top/genres', { params: { query } })),
  recent: (query: RecentParams = {}) =>
    unwrap(client.GET('/api/stats/recent', { params: { query } })),
  rhythm: (query?: RangeParams) => unwrap(client.GET('/api/stats/rhythm', { params: { query } })),
  calendar: (query: CalendarParams) =>
    unwrap(client.GET('/api/stats/calendar', { params: { query } })),
  streaks: (query: StreaksParams = {}) =>
    unwrap(client.GET('/api/stats/streaks', { params: { query } })),
  discoveries: (query?: DiscoveriesParams) =>
    unwrap(client.GET('/api/stats/discoveries', { params: { query } })),
  repeats: (query?: RepeatsParams) =>
    unwrap(client.GET('/api/stats/repeats', { params: { query } })),
  artist: (id: string, query?: ArtistDetailParams) =>
    unwrap(
      client.GET('/api/stats/artists/{artist_id}', { params: { path: { artist_id: id }, query } }),
    ),

  // rewind
  rewindYears: (tz?: string) =>
    unwrap(client.GET('/api/rewind/years', { params: { query: { tz } } })),
  rewind: (query: RewindParams) => unwrap(client.GET('/api/rewind', { params: { query } })),

  // social
  leaderboard: (query?: LeaderboardParams) =>
    unwrap(client.GET('/api/leaderboard', { params: { query } })),
  searchUsers: (q: string) => unwrap(client.GET('/api/users/search', { params: { query: { q } } })),
  user: (id: string, query?: ProfileParams) =>
    unwrap(client.GET('/api/users/{spotify_id}', { params: { path: { spotify_id: id }, query } })),
  compare: (id: string, query?: CompareParams) =>
    unwrap(
      client.GET('/api/compare/{spotify_id}', { params: { path: { spotify_id: id }, query } }),
    ),
  searchArtists: (q: string) =>
    unwrap(client.GET('/api/artists/search', { params: { query: { q } } })),

  // playlists
  playlists: () => unwrap(client.GET('/api/playlists')),
  previewPlaylist: (body: PlaylistParams) =>
    unwrap(client.POST('/api/playlists/preview', { body })),
  createPlaylist: (body: PlaylistParams) => unwrap(client.POST('/api/playlists', { body })),
  refreshPlaylist: (id: number) =>
    unwrap(client.POST('/api/playlists/{playlist_id}/refresh', path({ playlist_id: id }))),
  deletePlaylist: (id: number) =>
    unwrap(client.DELETE('/api/playlists/{playlist_id}', path({ playlist_id: id }))),
}

export type Api = typeof api
