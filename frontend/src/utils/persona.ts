import type { Persona } from '@/api/types'

export interface PersonaInfo {
  title: string
  blurb: string
  hours: string
}

export const PERSONAS: Record<Persona, PersonaInfo> = {
  early_bird: {
    title: 'Early bird',
    blurb: 'Your music starts before the coffee does. Mornings are your prime listening time.',
    hours: '05:00 – 11:00',
  },
  daytime: {
    title: 'Daytime listener',
    blurb: 'You soundtrack the working day — steady listening from late morning to afternoon.',
    hours: '11:00 – 17:00',
  },
  evening: {
    title: 'Evening unwinder',
    blurb: 'The sun goes down, the volume goes up. Evenings belong to your playlists.',
    hours: '17:00 – 22:00',
  },
  night_owl: {
    title: 'Night owl',
    blurb: 'When everyone else is asleep, you are pressing play. The late hours are yours.',
    hours: '22:00 – 05:00',
  },
}

export function personaInfo(p: Persona | null | undefined): PersonaInfo | null {
  return p ? PERSONAS[p] : null
}
