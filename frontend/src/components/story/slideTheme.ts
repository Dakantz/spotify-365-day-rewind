import type { Slide, SlideKind } from '@/api/types'

export interface SlideTheme {
  bg: string
  fg: string
  /** wave colours, far (pale) → near (strong) */
  waves: readonly string[]
  /** accent used for highlights on the slide */
  accent: string
  /** how long the slide stays up */
  ms: number
}

const INK = '#0b130f'

export const SLIDE_THEMES: Record<SlideKind, SlideTheme> = {
  intro: {
    bg: '#1fdf67',
    fg: INK,
    waves: ['#5ee98f', '#3fd975', '#17b552', '#0b8a3c', '#06622a'],
    accent: INK,
    ms: 5000,
  },
  minutes: {
    bg: '#ffd23f',
    fg: INK,
    waves: ['#ffe27e', '#ffc533', '#ffad2e', '#ff8a2a'],
    accent: '#ff5a36',
    ms: 7000,
  },
  top_artist: {
    bg: '#c9a7ff',
    fg: '#160a2e',
    waves: ['#d8c0ff', '#b48cff', '#9a6bf5', '#7b4be0'],
    accent: '#160a2e',
    ms: 7000,
  },
  top_artists: {
    bg: '#ff5a36',
    fg: '#1a0602',
    waves: ['#ff8c70', '#ff7350', '#e8461f', '#c2330f'],
    accent: '#ffd23f',
    ms: 9000,
  },
  top_track: {
    bg: '#ff8fc8',
    fg: '#2a0718',
    waves: ['#ffb3da', '#ff9fd0', '#f479b6', '#e0569c'],
    accent: '#2a0718',
    ms: 7000,
  },
  top_tracks: {
    bg: '#0b130f',
    fg: '#f1f7f2',
    waves: ['#11241a', '#123a24', '#11532f', '#0f6d3a', '#1fdf67'],
    accent: '#1fdf67',
    ms: 9000,
  },
  genres: {
    bg: '#1fdf67',
    fg: INK,
    waves: ['#7af0a4', '#4ee586', '#22c95f', '#12a34a'],
    accent: INK,
    ms: 8000,
  },
  persona: {
    bg: '#1b0f33',
    fg: '#f4eeff',
    waves: ['#241544', '#2f1b5a', '#3d2475', '#5a35a6', '#c9a7ff'],
    accent: '#c9a7ff',
    ms: 8000,
  },
  peak_day: {
    bg: '#ffd23f',
    fg: INK,
    waves: ['#fff0b8', '#ffe066', '#ffc81f', '#f5b400'],
    accent: '#ff5a36',
    ms: 7000,
  },
  streak: {
    bg: '#ff5a36',
    fg: '#1a0602',
    waves: ['#ffa48d', '#ff8a6b', '#f26a45', '#d9481f'],
    accent: '#ffd23f',
    ms: 7000,
  },
  discoveries: {
    bg: '#c9a7ff',
    fg: '#160a2e',
    waves: ['#e0ccff', '#c6a3ff', '#ab80ff', '#ff8fc8'],
    accent: '#160a2e',
    ms: 7000,
  },
  on_repeat: {
    bg: '#ff8fc8',
    fg: '#2a0718',
    waves: ['#ffc4e2', '#ffa6d4', '#ff7dbd', '#ff5a36'],
    accent: '#2a0718',
    ms: 7000,
  },
  outro: {
    bg: '#0b130f',
    fg: '#f1f7f2',
    waves: ['#14251b', '#1fdf67', '#ffd23f', '#ff5a36', '#c9a7ff'],
    accent: '#1fdf67',
    ms: 12000,
  },
}

export function themeFor(slide: Slide | undefined): SlideTheme {
  return SLIDE_THEMES[slide?.kind ?? 'intro']
}

/** Artwork URLs shown on a slide (used to preload the next one). */
export function slideImages(slide: Slide | undefined): string[] {
  if (!slide) return []
  const urls: (string | null | undefined)[] = []
  switch (slide.kind) {
    case 'top_artist':
      urls.push(slide.artist.image_url)
      break
    case 'top_artists':
      urls.push(...slide.artists.map((a) => a.artist.image_url))
      break
    case 'top_track':
    case 'on_repeat':
      urls.push(slide.track.image_url)
      break
    case 'top_tracks':
      urls.push(...slide.tracks.map((t) => t.track.image_url))
      break
    case 'peak_day':
      urls.push(slide.top_track?.image_url)
      break
    case 'discoveries':
      urls.push(...slide.highlight.map((a) => a.image_url))
      break
    case 'outro':
      urls.push(slide.top_artist?.image_url, slide.top_track?.image_url)
      break
  }
  return urls.filter((u): u is string => !!u)
}

/** Short label for a slide, used for announcements and the slide's accessible name. */
export function slideLabel(slide: Slide | undefined): string {
  if (!slide) return ''
  switch (slide.kind) {
    case 'intro':
      return slide.title
    case 'minutes':
      return 'Minutes listened'
    case 'top_artist':
      return `Your top artist: ${slide.artist.name}`
    case 'top_artists':
      return 'Your top artists'
    case 'top_track':
      return `Your top song: ${slide.track.name}`
    case 'top_tracks':
      return 'Your top songs'
    case 'genres':
      return 'Your genres'
    case 'persona':
      return 'Your listening persona'
    case 'peak_day':
      return 'Your biggest day'
    case 'streak':
      return 'Your longest streak'
    case 'discoveries':
      return 'New discoveries'
    case 'on_repeat':
      return 'On repeat'
    case 'outro':
      return 'Your summary'
  }
}
