import { mkdirSync } from 'node:fs'
import { join } from 'node:path'
import { expect, type Page } from '@playwright/test'

export const SCREENS_DIR = process.env.SCREENS_DIR ?? 'test-results/screens'

/** Skip the OAuth round-trip: the mock API accepts any bearer token. */
export async function loginWithToken(page: Page, opts: { theme?: 'light' | 'dark' } = {}) {
  await page.addInitScript((theme) => {
    localStorage.setItem('rewind.token', 'mock.jwt.token')
    if (theme) localStorage.setItem('rewind.theme', theme)
  }, opts.theme ?? 'dark')
}

export async function screenshot(page: Page, name: string, fullPage = false) {
  mkdirSync(SCREENS_DIR, { recursive: true })
  await page.screenshot({ path: join(SCREENS_DIR, `${name}.png`), fullPage })
}

export async function expectNoHorizontalOverflow(page: Page) {
  const { scrollWidth, clientWidth } = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }))
  expect(scrollWidth, 'page must not scroll sideways').toBeLessThanOrEqual(clientWidth)
}

/** Every main view, with a heading that proves it rendered. */
export const VIEWS: { path: string; heading: RegExp }[] = [
  { path: '/', heading: /good (morning|afternoon|evening)|up late/i },
  { path: '/rhythm', heading: /your rhythm/i },
  { path: '/explore', heading: /^explore$/i },
  { path: '/community', heading: /^community$/i },
  { path: '/playlists', heading: /^playlists$/i },
  { path: '/settings', heading: /^settings$/i },
  { path: '/about', heading: /about rewind/i },
  { path: '/u/user_noorhaddad', heading: /noor haddad/i },
  { path: '/compare/user_noorhaddad', heading: /you and noor/i },
  { path: '/artist/ar0000junipervale', heading: /juniper vale/i },
  { path: '/does-not-exist', heading: /this track skipped/i },
]
