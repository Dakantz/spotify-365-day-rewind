import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  api,
  ApiError,
  errorMessage,
  isSpotifyError,
  setFetch,
  setUploader,
  xhrUploader,
  type UploadRequest,
} from '../client'
import { tokenStorage } from '../token'

describe('error helpers', () => {
  afterEach(() => setFetch(null))

  it('keeps the backend code and shows Spotify outage details verbatim', async () => {
    setFetch(
      async () =>
        new Response(
          JSON.stringify({
            detail: 'Spotify could not be reached. Please try again in a moment.',
            code: 'spotify_unavailable',
          }),
          { status: 503 },
        ),
    )
    const err = await api.playlists().catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect((err as ApiError).code).toBe('spotify_unavailable')
    expect(isSpotifyError(err)).toBe(true)
    expect(errorMessage(err)).toBe('Spotify could not be reached. Please try again in a moment.')
  })

  it('uses friendly text for our own 5xx, 404 and network errors', () => {
    expect(errorMessage(new ApiError(500, 'boom'))).toMatch(/hiccup/)
    expect(errorMessage(new ApiError(404, 'Not found'))).toMatch(/could not find/)
    expect(errorMessage(new TypeError('fetch failed'))).toMatch(/reach the server/)
    expect(errorMessage(new ApiError(409, 'An import is already running'))).toBe(
      'An import is already running',
    )
  })
})

describe('import upload', () => {
  afterEach(() => {
    setUploader(xhrUploader)
    localStorage.clear()
  })

  it('posts multipart files with the token and reports progress', async () => {
    tokenStorage.set('jwt-1')
    let seen: UploadRequest | null = null
    setUploader(async (req) => {
      seen = req
      req.onProgress?.({ loaded: 5, total: 10 })
      return { status: 202, body: JSON.stringify({ id: 'abc', state: 'queued' }) }
    })
    const progress = vi.fn()
    const file = new File(['[]'], 'Streaming_History_Audio_2020.json', { type: 'application/json' })
    const res = await api.startImport([file], { onProgress: progress })
    expect(res).toMatchObject({ id: 'abc', state: 'queued' })
    expect(seen!.url).toBe('/api/me/imports')
    expect(seen!.headers.Authorization).toBe('Bearer jwt-1')
    expect((seen!.form.getAll('files')[0] as File).name).toBe('Streaming_History_Audio_2020.json')
    expect(progress).toHaveBeenCalledWith({ loaded: 5, total: 10 })
  })

  it.each([409, 413, 415])('turns %i into an ApiError with the detail', async (status) => {
    setUploader(async () => ({ status, body: JSON.stringify({ detail: `nope ${status}` }) }))
    const err = await api.startImport([new File(['x'], 'a.json')]).catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect((err as ApiError).status).toBe(status)
    expect((err as ApiError).message).toBe(`nope ${status}`)
  })

  it('shows the first validation message of a 422', async () => {
    setUploader(async () => ({
      status: 422,
      body: JSON.stringify({
        detail: [{ loc: ['body', 'files'], msg: 'Choose at least one file.', type: 'value_error' }],
      }),
    }))
    const err = await api.startImport([]).catch((e: unknown) => e)
    expect((err as ApiError).status).toBe(422)
    expect(errorMessage(err)).toBe('Choose at least one file.')
  })
})
