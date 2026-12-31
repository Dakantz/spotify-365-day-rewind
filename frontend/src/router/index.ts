import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { tokenStorage } from '@/api/token'

declare module 'vue-router' {
  interface RouteMeta {
    /** reachable without logging in */
    public?: boolean
    /** 'bare' renders without navigation chrome (stories, callback) */
    layout?: 'bare'
    title?: string
  }
}

export const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'home',
    component: () => import('@/views/HomeView.vue'),
    meta: { public: true },
  },
  {
    path: '/callback',
    name: 'callback',
    component: () => import('@/views/CallbackView.vue'),
    meta: { public: true, layout: 'bare', title: 'Logging in' },
  },
  {
    path: '/rewind/:year?',
    name: 'rewind',
    component: () => import('@/views/RewindView.vue'),
    meta: { layout: 'bare', title: 'Rewind' },
  },
  {
    path: '/rhythm',
    name: 'rhythm',
    component: () => import('@/views/RhythmView.vue'),
    meta: { title: 'Rhythm' },
  },
  {
    path: '/explore',
    name: 'explore',
    component: () => import('@/views/ExploreView.vue'),
    meta: { title: 'Explore' },
  },
  {
    path: '/artist/:id',
    name: 'artist',
    component: () => import('@/views/ArtistView.vue'),
    meta: { title: 'Artist' },
  },
  {
    path: '/community',
    name: 'community',
    component: () => import('@/views/CommunityView.vue'),
    meta: { title: 'Community' },
  },
  {
    path: '/u/:id',
    name: 'profile',
    component: () => import('@/views/ProfileView.vue'),
    meta: { title: 'Profile' },
  },
  {
    path: '/compare/:id',
    name: 'compare',
    component: () => import('@/views/CompareView.vue'),
    meta: { title: 'Compare' },
  },
  {
    path: '/playlists',
    name: 'playlists',
    component: () => import('@/views/PlaylistsView.vue'),
    meta: { title: 'Playlists' },
  },
  {
    path: '/settings',
    name: 'settings',
    component: () => import('@/views/SettingsView.vue'),
    meta: { title: 'Settings' },
  },
  {
    path: '/about',
    name: 'about',
    component: () => import('@/views/AboutView.vue'),
    meta: { public: true, title: 'About' },
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('@/views/NotFoundView.vue'),
    meta: { public: true, title: 'Not found' },
  },
]

export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior(to, _from, saved) {
    if (saved) return saved
    if (to.hash) return { el: to.hash }
    return { top: 0 }
  },
})

router.beforeEach((to) => {
  if (!to.meta.public && !tokenStorage.get()) {
    return { name: 'home', query: to.fullPath !== '/' ? { next: to.fullPath } : {} }
  }
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · Rewind` : '365 days of rewind'
})
