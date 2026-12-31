import type { IconName } from '@/components/ui/icons'

export interface NavItem {
  to: string
  label: string
  icon: IconName
}

export const NAV_ITEMS: NavItem[] = [
  { to: '/', label: 'Home', icon: 'home' },
  { to: '/rhythm', label: 'Rhythm', icon: 'pulse' },
  { to: '/explore', label: 'Explore', icon: 'compass' },
  { to: '/community', label: 'Community', icon: 'users' },
  { to: '/playlists', label: 'Playlists', icon: 'playlist' },
]
