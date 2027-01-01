/**
 * API types for the app, derived from the generated OpenAPI schema (./schema.gen.ts).
 *
 * Every API model is an alias of `components['schemas'][...]`; unions and query-param
 * helpers are derived from the schema/operations instead of being re-declared, so a
 * backend change surfaces as a compile error after `npm run api:generate`.
 * Only the types in the "frontend-only" section at the bottom are hand-written.
 */
import type { components, operations, paths } from './schema.gen'

export type { components, operations, paths }

type Schemas = components['schemas']

// ---- generic helpers ---------------------------------------------------------

export type OperationId = keyof operations

type SuccessStatus = 200 | 201 | 202

/** JSON body of the (single) 2xx response of an operation object. */
export type SuccessJson<Op> = Op extends { responses: infer R }
  ? {
      [S in keyof R & SuccessStatus]: R[S] extends { content: { 'application/json': infer T } }
        ? T
        : never
    }[keyof R & SuccessStatus]
  : never

/** JSON body of the 2xx response of the operation with this operationId. */
export type ResponseOf<Op extends OperationId> = SuccessJson<operations[Op]>

/** Query parameters of an operation (all optional ones stay optional). */
export type QueryOf<Op extends OperationId> = NonNullable<operations[Op]['parameters']['query']>

/** JSON request body of an operation object (`never` if it takes none). */
export type JsonBody<Op> = Op extends { requestBody: { content: { 'application/json': infer T } } }
  ? T
  : never

/** JSON request body of the operation with this operationId. */
export type BodyOf<Op extends OperationId> = JsonBody<operations[Op]>

// ---- common ------------------------------------------------------------------

export type Message = Schemas['Message']
export type Health = Schemas['Health']
export type ErrorResponse = Schemas['ErrorResponse']
export type HTTPValidationError = Schemas['HTTPValidationError']
export type ValidationError = Schemas['ValidationError']

export type TrackRef = Schemas['TrackRef']
export type ArtistRef = Schemas['ArtistRef']
export type AlbumRef = Schemas['AlbumRef']
export type PublicUser = Schemas['PublicUser']
export type RankedTrack = Schemas['RankedTrack']
export type RankedArtist = Schemas['RankedArtist']
export type RankedAlbum = Schemas['RankedAlbum']
export type RankedGenre = Schemas['RankedGenre']
export type RecentPlay = Schemas['RecentPlay']
export type DateRange = Schemas['DateRange']

// ---- user / auth -------------------------------------------------------------

export type Me = Schemas['Me']
export type MeUpdate = Schemas['MeUpdate']
export type LoginUrl = Schemas['LoginUrl']
export type CallbackRequest = Schemas['CallbackRequest']
export type AuthResponse = Schemas['AuthResponse']

// ---- stats -------------------------------------------------------------------

export type PeriodTotals = Schemas['PeriodTotals']
export type Summary = Schemas['Summary']
export type TimelinePoint = Schemas['TimelinePoint']
export type Timeline = Schemas['Timeline']
export type Scale = Timeline['scale']
export type Rhythm = Schemas['Rhythm']
export type Persona = NonNullable<Rhythm['persona']>
export type CalendarDay = Schemas['CalendarDay']
export type Calendar = Schemas['Calendar']
export type Streaks = Schemas['Streaks']
export type Discovery = Schemas['Discovery']
export type Discoveries = Schemas['Discoveries']
export type RepeatDay = Schemas['RepeatDay']
export type ArtistDetail = Schemas['ArtistDetail']
export type NowPlaying = Schemas['NowPlaying']

// ---- social ------------------------------------------------------------------

export type LeaderboardEntry = Schemas['LeaderboardEntry']
export type PublicProfile = Schemas['PublicProfile']
export type SharedArtist = Schemas['SharedArtist']
export type Comparison = Schemas['Comparison']

// ---- playlists ---------------------------------------------------------------

/** Request body of POST /playlists and /playlists/preview (`description` optional). */
export type PlaylistParams = Schemas['PlaylistParams-Input']
/** `params` as returned inside `PlaylistOut` (every field present). */
export type PlaylistParamsOut = Schemas['PlaylistParams-Output']
export type PlaylistMode = PlaylistParams['mode']
export type PlaylistFilter = PlaylistParams['filtering']
export type RefreshInterval = PlaylistParams['refreshEvery']
export type PlaylistSource = PlaylistParams['source']
export type PlaylistOut = Schemas['PlaylistOut']

// ---- rewind ------------------------------------------------------------------

export type Rewind = Schemas['Rewind']
export type RewindPeriods = Schemas['RewindPeriods']
export type Slide = Rewind['slides'][number]
export type SlideKind = Slide['kind']
/** The slide variant with the given `kind`. */
export type SlideOf<K extends SlideKind> = Extract<Slide, { kind: K }>

export type IntroSlide = SlideOf<'intro'>
export type MinutesSlide = SlideOf<'minutes'>
export type TopArtistSlide = SlideOf<'top_artist'>
export type TopArtistsSlide = SlideOf<'top_artists'>
export type TopTrackSlide = SlideOf<'top_track'>
export type TopTracksSlide = SlideOf<'top_tracks'>
export type GenreSlide = SlideOf<'genres'>
export type PersonaSlide = SlideOf<'persona'>
export type PeakDaySlide = SlideOf<'peak_day'>
export type StreakSlide = SlideOf<'streak'>
export type DiscoveriesSlide = SlideOf<'discoveries'>
export type OnRepeatSlide = SlideOf<'on_repeat'>
export type OutroSlide = SlideOf<'outro'>

// ---- full-history import -----------------------------------------------------

export type ImportStatus = Schemas['ImportStatus']
export type ImportState = ImportStatus['state']
export type ImportKind = NonNullable<ImportStatus['kind']>

// ---- query params (derived from the operations) ------------------------------

export type Scope = NonNullable<QueryOf<'summary'>['scope']>
/** `from`/`to`/`scope`/`tz` – accepted by summary, rhythm, … */
export type RangeParams = QueryOf<'summary'>
/** Range + paging for the top lists. */
export type ListParams = QueryOf<'topTracks'>
export type TimelineParams = QueryOf<'timeline'>
export type RecentParams = QueryOf<'recent'>
export type CalendarParams = QueryOf<'calendar'>
export type StreaksParams = QueryOf<'streaks'>
export type DiscoveriesParams = QueryOf<'discoveries'>
export type RepeatsParams = QueryOf<'repeats'>
export type ArtistDetailParams = QueryOf<'artistDetail'>
export type RewindParams = QueryOf<'getRewind'>
export type LeaderboardParams = QueryOf<'leaderboard'>
export type ProfileParams = QueryOf<'userProfile'>
export type CompareParams = QueryOf<'compareUsers'>

/** Every API path (with the `/api` prefix). */
export type ApiPath = keyof paths

// ---- frontend-only (hand-written, not part of the API) -----------------------
// Readability aliases: the spec declares these as plain strings (format date-time / date).

/** ISO-8601 datetime string (naive UTC from the backend). */
export type IsoDateTime = string
/** `YYYY-MM-DD` */
export type IsoDate = string
