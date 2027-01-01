/**
 * Mock full-history import: accepts uploads like POST /me/imports and advances the job
 * through queued → resolving → importing → done on a timer, so the UI can be exercised
 * without a backend. A file name containing "broken" makes the job fail while resolving.
 */
import type { ImportStatus } from '@/api/types'
import { HttpError } from './http'

export const IMPORT_PHASES_MS = { queued: 800, resolving: 2400, importing: 2400 } as const
const MAX_BYTES = 300 * 1024 * 1024

export class ImportHttpError extends HttpError {}

/** The job's own copy; `progress` is read-only (computed) in the API schema. */
type JobStatus = { -readonly [K in keyof ImportStatus]: ImportStatus[K] }

interface Job {
  status: JobStatus
  started: number
  fail: boolean
}

const jobs: Job[] = []

export interface UploadedFile {
  name: string
  size: number
}

function counts(files: UploadedFile[]) {
  const bytes = files.reduce((a, f) => a + f.size, 0)
  const entries = Math.max(120, Math.round(bytes / 260))
  const plays = Math.round(entries * 0.78)
  return {
    entries,
    plays,
    skipped_short: Math.round(entries * 0.17),
    skipped_non_music: Math.round(entries * 0.04),
    skipped_invalid: 0,
    duplicates: entries - plays - Math.round(entries * 0.17) - Math.round(entries * 0.04),
    tracks_total: Math.max(20, Math.round(plays / 6)),
  }
}

function advance(job: Job, now = Date.now()): ImportStatus {
  const s = job.status
  if (s.state === 'done' || s.state === 'failed') return s
  const t = now - job.started
  const { queued, resolving, importing } = IMPORT_PHASES_MS
  const iso = new Date(now).toISOString().slice(0, 19)
  s.updated_at = iso
  if (t < queued) {
    s.state = 'queued'
  } else if (t < queued + resolving) {
    const f = (t - queued) / resolving
    s.state = 'resolving'
    s.lookups_done = Math.floor(s.tracks_total * f)
    s.tracks_unresolved = Math.floor(s.lookups_done * 0.01)
    s.tracks_resolved = s.lookups_done - s.tracks_unresolved
    if (job.fail && f > 0.5) {
      s.state = 'failed'
      s.error = 'Spotify could not be reached while matching your tracks. Please try again later.'
      s.finished_at = iso
    }
  } else if (t < queued + resolving + importing) {
    const f = (t - queued - resolving) / importing
    s.state = 'importing'
    s.lookups_done = s.tracks_total
    s.tracks_unresolved = Math.floor(s.tracks_total * 0.01)
    s.tracks_resolved = s.tracks_total - s.tracks_unresolved
    s.plays_processed = Math.floor(s.plays * f)
    s.plays_unresolved = Math.floor(s.plays_processed * 0.005)
    s.plays_existing = Math.floor(s.plays_processed * 0.08)
    s.plays_imported = s.plays_processed - s.plays_existing - s.plays_unresolved
  } else {
    s.state = 'done'
    s.lookups_done = s.tracks_total
    s.tracks_unresolved = Math.floor(s.tracks_total * 0.01)
    s.tracks_resolved = s.tracks_total - s.tracks_unresolved
    s.plays_processed = s.plays
    s.plays_unresolved = Math.floor(s.plays * 0.005)
    s.plays_existing = Math.floor(s.plays * 0.08)
    s.plays_imported = s.plays - s.plays_existing - s.plays_unresolved
    s.finished_at = iso
  }
  s.progress = progressOf(s)
  return s
}

/** Same formula as the backend's computed `progress`. */
export function progressOf(s: ImportStatus): number {
  if (s.state === 'done') return 1
  if (s.state === 'queued' || (s.state === 'failed' && !s.plays_processed)) return 0
  const resolve = s.tracks_total ? s.lookups_done / s.tracks_total : 1
  const insert = s.state === 'resolving' ? 0 : s.plays ? s.plays_processed / s.plays : 1
  return Math.round(Math.min(1, 0.5 * resolve + 0.5 * insert) * 1000) / 1000
}

export function createImport(files: UploadedFile[], now = Date.now()): ImportStatus {
  if (!files.length) throw new ImportHttpError(422, 'Choose at least one file.')
  if (files.length > 100) throw new ImportHttpError(422, 'Upload at most 100 files at once.')
  const bad = files.find((f) => !/\.(zip|json)$/i.test(f.name))
  if (bad)
    throw new ImportHttpError(
      415,
      `${bad.name} is neither a zip archive nor JSON. Upload the zip from Spotify or the JSON files inside it.`,
    )
  if (files.reduce((a, f) => a + f.size, 0) > MAX_BYTES)
    throw new ImportHttpError(413, 'The upload is larger than 300 MB.')
  if (jobs.some((j) => !['done', 'failed'].includes(advance(j, now).state)))
    throw new ImportHttpError(409, 'An import is already running. Wait until it has finished.')

  const extended = files.some((f) =>
    /extended|endsong|Streaming_History_Audio|\.zip$/i.test(f.name),
  )
  const c = counts(files)
  const iso = new Date(now).toISOString().slice(0, 19)
  const status: JobStatus = {
    id: Math.random().toString(16).slice(2, 18).padEnd(16, '0'),
    state: 'queued',
    kind: extended ? 'extended' : 'basic',
    error: null,
    created_at: iso,
    updated_at: iso,
    finished_at: null,
    files: files.map((f) =>
      f.name.endsWith('.zip')
        ? `Spotify Extended Streaming History/Streaming_History_Audio_2016-2026_0.json`
        : f.name,
    ),
    ignored_files: files.some((f) => f.name.endsWith('.zip'))
      ? ['Spotify Extended Streaming History/Streaming_History_Video_2019-2026.json']
      : [],
    ...c,
    first_play: '2016-03-02T18:22:10',
    last_play: new Date(now - 86_400_000).toISOString().slice(0, 19),
    tracks_resolved: 0,
    tracks_unresolved: 0,
    lookups_done: 0,
    plays_processed: 0,
    plays_imported: 0,
    plays_existing: 0,
    plays_unresolved: 0,
    progress: 0,
  }
  jobs.unshift({ status, started: now, fail: files.some((f) => /broken/i.test(f.name)) })
  return structuredClone(status)
}

export function listImports(now = Date.now()): ImportStatus[] {
  return jobs.slice(0, 20).map((j) => structuredClone(advance(j, now)))
}

export function getImport(id: string, now = Date.now()): ImportStatus {
  const job = jobs.find((j) => j.status.id === id)
  if (!job) throw new ImportHttpError(404, 'Import not found')
  return structuredClone(advance(job, now))
}

/** Test helper */
export function resetImports(): void {
  jobs.length = 0
}
