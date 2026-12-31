import type { Component } from 'vue'
import type { SlideKind } from '@/api/types'
import SlideDiscoveries from './SlideDiscoveries.vue'
import SlideGenres from './SlideGenres.vue'
import SlideIntro from './SlideIntro.vue'
import SlideMinutes from './SlideMinutes.vue'
import SlideOnRepeat from './SlideOnRepeat.vue'
import SlideOutro from './SlideOutro.vue'
import SlidePeakDay from './SlidePeakDay.vue'
import SlidePersona from './SlidePersona.vue'
import SlideStreak from './SlideStreak.vue'
import SlideTopArtist from './SlideTopArtist.vue'
import SlideTopArtists from './SlideTopArtists.vue'
import SlideTopTrack from './SlideTopTrack.vue'
import SlideTopTracks from './SlideTopTracks.vue'

/** One component per slide kind. */
export const SLIDE_COMPONENTS: Record<SlideKind, Component> = {
  intro: SlideIntro,
  minutes: SlideMinutes,
  top_artist: SlideTopArtist,
  top_artists: SlideTopArtists,
  top_track: SlideTopTrack,
  top_tracks: SlideTopTracks,
  genres: SlideGenres,
  persona: SlidePersona,
  peak_day: SlidePeakDay,
  streak: SlideStreak,
  discoveries: SlideDiscoveries,
  on_repeat: SlideOnRepeat,
  outro: SlideOutro,
}
