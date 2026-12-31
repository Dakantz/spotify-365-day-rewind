/**
 * TypeScript mirror of the backend Pydantic models (backend/app/schemas/*.py).
 * Datetimes arrive as ISO-8601 strings, dates as `YYYY-MM-DD`.
 */

export type IsoDateTime = string
export type IsoDate = string

export type Scope = 'me' | 'global'
export type Scale = 'hour' | 'day' | 'week' | 'month'
export type Persona = 'early_bird' | 'daytime' | 'evening' | 'night_owl'

// ---- common ---------------------------------------------------------------

export interface Message {
  message: string
}

export interface TrackRef {
  id: string
  uri: string
  name: string
  artist_id: string
  artist_name: string
  album_id: string
  album_name: string
  image_url: string | null
  duration_ms: number
  explicit: boolean
}

export interface ArtistRef {
  id: string
  uri: string
  name: string
  image_url: string | null
  genres: string[]
}

export interface AlbumRef {
  id: string
  uri: string
  name: string
  artist_name: string
  image_url: string | null
}

export interface PublicUser {
  id: string
  name: string
  image_url: string | null
}

export interface RankedTrack {
  rank: number
  track: TrackRef
  plays: number
  minutes: number
}

export interface RankedArtist {
  rank: number
  artist: ArtistRef
  plays: number
  minutes: number
}

export interface RankedAlbum {
  rank: number
  album: AlbumRef
  plays: number
  minutes: number
}

export interface RankedGenre {
  rank: number
  genre: string
  plays: number
  minutes: number
  /** 0..1 of total minutes in the period */
  share: number
}

export interface RecentPlay {
  played_at: IsoDateTime
  track: TrackRef
}

export interface DateRange {
  start: IsoDate
  end: IsoDate
  length: number
}

// ---- user / auth ----------------------------------------------------------

export interface Me {
  id: string
  name: string
  email: string
  image_url: string | null
  report_weekly: boolean
  report_monthly: boolean
  allow_public_display: boolean
  first_play: IsoDateTime | null
  total_plays: number
}

export interface MeUpdate {
  report_weekly?: boolean
  report_monthly?: boolean
  allow_public_display?: boolean
}

export interface LoginUrl {
  url: string
  state: string
}

export interface CallbackRequest {
  code: string
  redirect_uri: string
}

export interface AuthResponse {
  token: string
  user: Me
}

// ---- stats ----------------------------------------------------------------

export interface PeriodTotals {
  plays: number
  minutes: number
}

export interface Summary {
  start: IsoDateTime
  end: IsoDateTime
  plays: number
  minutes: number
  unique_tracks: number
  unique_artists: number
  unique_albums: number
  active_days: number
  avg_minutes_per_active_day: number
  new_artists: number
  explicit_share: number
  avg_track_minutes: number
  previous: PeriodTotals | null
}

export interface TimelinePoint {
  start: IsoDateTime
  plays: number
  minutes: number
}

export interface Timeline {
  scale: Scale
  points: TimelinePoint[]
}

export interface Rhythm {
  /** [7][24] minutes, weekday 0 = Monday */
  heatmap: number[][]
  by_hour: number[]
  by_weekday: number[]
  peak_hour: number | null
  peak_weekday: number | null
  persona: Persona | null
  tz: string
}

export interface CalendarDay {
  date: IsoDate
  plays: number
  minutes: number
}

export interface Calendar {
  year: number
  days: CalendarDay[]
  max_minutes: number
  total_minutes: number
}

export interface Streaks {
  current: DateRange | null
  longest: DateRange | null
}

export interface Discovery {
  artist: ArtistRef
  first_played: IsoDateTime
  plays: number
}

export interface Discoveries {
  count: number
  artists: Discovery[]
}

export interface RepeatDay {
  track: TrackRef
  date: IsoDate
  plays: number
}

export interface ArtistDetail {
  artist: ArtistRef
  plays: number
  minutes: number
  first_played: IsoDateTime | null
  last_played: IsoDateTime | null
  rank: number | null
  share: number
  timeline: TimelinePoint[]
  top_tracks: RankedTrack[]
  listener_rank: number | null
  listeners: number
}

export interface NowPlaying {
  is_playing: boolean
  track: TrackRef | null
  progress_ms: number | null
}

// ---- social ---------------------------------------------------------------

export interface LeaderboardEntry {
  rank: number
  user: PublicUser
  plays: number
  minutes: number
  is_me: boolean
}

export interface PublicProfile {
  user: PublicUser
  top_artists: RankedArtist[]
  top_tracks: RankedTrack[]
  recent: RecentPlay[]
  minutes_30d: number
}

export interface SharedArtist {
  artist: ArtistRef
  my_minutes: number
  their_minutes: number
}

export interface Comparison {
  me: PublicUser
  other: PublicUser
  match: number
  shared_artists: SharedArtist[]
  shared_tracks: RankedTrack[]
  only_me: ArtistRef[]
  only_them: ArtistRef[]
}

// ---- playlists ------------------------------------------------------------

export type PlaylistMode = 'TOP' | 'COLLABORATIVE' | 'RECOMMENDATIONS' | 'REDISCOVER'
export type PlaylistFilter = 'TOP' | 'TOP_UPBEAT' | 'TOP_CHILL'
export type RefreshInterval = 'DAILY' | 'WEEKLY' | 'MONTHLY' | 'NEVER'
export type PlaylistSource = 'PERSONAL' | 'GLOBAL'

export interface PlaylistParams {
  name: string
  mode: PlaylistMode
  filtering: PlaylistFilter
  refreshEvery: RefreshInterval
  timespan_ms: number
  source: PlaylistSource
  description?: string | null
  with_user: string[]
}

export interface PlaylistOut {
  id: number
  uri: string
  url: string
  params: PlaylistParams
  created: IsoDateTime
  last_update: IsoDateTime
  active: boolean
}

// ---- rewind ---------------------------------------------------------------

export interface IntroSlide {
  kind: 'intro'
  title: string
  user_name: string
}
export interface MinutesSlide {
  kind: 'minutes'
  minutes: number
  plays: number
  days_equivalent: number
  previous_minutes: number | null
}
export interface TopArtistSlide {
  kind: 'top_artist'
  artist: ArtistRef
  plays: number
  minutes: number
  share: number
}
export interface TopArtistsSlide {
  kind: 'top_artists'
  artists: RankedArtist[]
}
export interface TopTrackSlide {
  kind: 'top_track'
  track: TrackRef
  plays: number
  minutes: number
  first_played: IsoDateTime | null
}
export interface TopTracksSlide {
  kind: 'top_tracks'
  tracks: RankedTrack[]
}
export interface GenreSlide {
  kind: 'genres'
  genres: RankedGenre[]
}
export interface PersonaSlide {
  kind: 'persona'
  persona: Persona
  peak_hour: number
  by_hour: number[]
}
export interface PeakDaySlide {
  kind: 'peak_day'
  date: IsoDate
  minutes: number
  plays: number
  top_track: TrackRef | null
}
export interface StreakSlide {
  kind: 'streak'
  longest: DateRange
  active_days: number
  total_days: number
}
export interface DiscoveriesSlide {
  kind: 'discoveries'
  count: number
  highlight: ArtistRef[]
}
export interface OnRepeatSlide {
  kind: 'on_repeat'
  track: TrackRef
  date: IsoDate
  plays: number
}
export interface OutroSlide {
  kind: 'outro'
  minutes: number
  top_artist: ArtistRef | null
  top_track: TrackRef | null
  top_genre: string | null
  persona: Persona | null
}

export type Slide =
  | IntroSlide
  | MinutesSlide
  | TopArtistSlide
  | TopArtistsSlide
  | TopTrackSlide
  | TopTracksSlide
  | GenreSlide
  | PersonaSlide
  | PeakDaySlide
  | StreakSlide
  | DiscoveriesSlide
  | OnRepeatSlide
  | OutroSlide

export type SlideKind = Slide['kind']

export interface Rewind {
  title: string
  start: IsoDateTime
  end: IsoDateTime
  slides: Slide[]
}

export interface RewindPeriods {
  years: number[]
}

// ---- full-history import (backend/app/schemas/imports.py) -------------------

export type ImportState = 'queued' | 'resolving' | 'importing' | 'done' | 'failed'
export type ImportKind = 'extended' | 'basic'

export interface ImportStatus {
  id: string
  state: ImportState
  /** export format that is imported */
  kind: ImportKind | null
  /** message for the user when failed */
  error: string | null
  created_at: IsoDateTime
  updated_at: IsoDateTime
  finished_at: IsoDateTime | null
  /** history files that are imported */
  files: string[]
  /** video/podcast files, basic files next to extended ones */
  ignored_files: string[]
  /** streams in those files */
  entries: number
  /** streams that count as music plays (>= 30 s), after in-upload dedupe */
  plays: number
  skipped_short: number
  skipped_non_music: number
  skipped_invalid: number
  duplicates: number
  /** naive UTC */
  first_play: IsoDateTime | null
  last_play: IsoDateTime | null
  tracks_total: number
  tracks_resolved: number
  tracks_unresolved: number
  lookups_done: number
  plays_processed: number
  /** new rows in plays */
  plays_imported: number
  /** already present (synced or imported before) */
  plays_existing: number
  plays_unresolved: number
  /** 0..1 – resolving is the first half, inserting the second */
  progress: number
}

// ---- query params ---------------------------------------------------------

export interface RangeParams {
  from?: string
  to?: string
  scope?: Scope
  tz?: string
}

export interface ListParams extends RangeParams {
  limit?: number
  offset?: number
}
