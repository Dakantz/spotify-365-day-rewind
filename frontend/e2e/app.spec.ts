import { expect, test } from '@playwright/test'
import { loginWithToken, screenshot, VIEWS } from './helpers'

test.describe('logged out', () => {
  test('landing → log in → dashboard', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByRole('heading', { level: 1 })).toContainText('Every play')
    await page.getByTestId('login').click()
    // the mock redirects straight back to /callback with code + state
    await expect(page.getByTestId('key-figures')).toBeVisible()
    await expect(page).toHaveURL(/\/$/)
    expect(await page.evaluate(() => localStorage.getItem('rewind.token'))).toBeTruthy()
  })

  test('callback rejects a mismatched state', async ({ page }) => {
    await page.goto('/callback?code=abc&state=forged')
    await expect(page.getByRole('alert')).toContainText('could not be verified')
  })

  test('protected routes redirect to the landing page', async ({ page }) => {
    await page.goto('/rhythm')
    await expect(page.getByTestId('login')).toBeVisible()
  })
})

test.describe('logged in', () => {
  test.beforeEach(async ({ page }) => loginWithToken(page))

  test('dashboard shows key figures and reacts to the period switcher', async ({ page }) => {
    await page.goto('/')
    const figures = page.getByTestId('key-figures')
    await expect(figures).toContainText('Minutes listened')
    await expect(figures).toContainText('Active days')
    await expect(page.getByTestId('now-playing')).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Top artists' })).toBeVisible()
    await expect(page.locator('.agrid__item').first()).toBeVisible()
    await expect(page.locator('.tlist__row').first()).toBeVisible()

    const switcher = page.getByTestId('period-switcher')
    await switcher.getByRole('radio', { name: 'Year' }).click()
    await expect(switcher.getByRole('radio', { name: 'Year' })).toHaveAttribute(
      'aria-checked',
      'true',
    )
    await switcher.getByRole('radio', { name: 'Custom' }).click()
    await expect(page.locator('input[type=date]')).toHaveCount(2)
    await switcher.getByRole('radio', { name: '4 weeks' }).click()
    await page.waitForTimeout(1600) // let count-ups settle
    await screenshot(page, 'desktop-dashboard', true)
  })

  for (const view of VIEWS) {
    test(`renders ${view.path}`, async ({ page }) => {
      const errors: string[] = []
      page.on('pageerror', (e) => errors.push(String(e)))
      await page.goto(view.path)
      await expect(page.getByRole('heading', { level: 1, name: view.heading })).toBeVisible()
      await expect(page.locator('[role=alert]')).toHaveCount(0)
      expect(errors).toEqual([])
    })
  }

  test('top navigation reaches every section', async ({ page }) => {
    await page.goto('/')
    const nav = page.getByRole('navigation', { name: 'Main' })
    for (const [label, heading] of [
      ['Rhythm', 'Your rhythm'],
      ['Explore', 'Explore'],
      ['Community', 'Community'],
      ['Playlists', 'Playlists'],
      ['Home', /Good|Up late/],
    ] as const) {
      await nav.getByRole('link', { name: label }).click()
      await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible()
    }
    await page.getByTestId('nav-settings').click()
    await expect(page.getByTestId('nav-settings')).toHaveAttribute('aria-current', 'page')
    await expect(page.getByRole('heading', { level: 1, name: 'Settings' })).toBeVisible()
  })

  test('explore tabs and paging', async ({ page }) => {
    await page.goto('/explore')
    const tabs = page.getByTestId('explore-tabs')
    await tabs.getByRole('radio', { name: 'Artists' }).click()
    await expect(page).toHaveURL(/tab=artists/)
    await expect(page.locator('.agrid__item').first()).toBeVisible()
    await tabs.getByRole('radio', { name: 'Genres' }).click()
    await expect(page.locator('.barlist__row').first()).toBeVisible()
    await tabs.getByRole('radio', { name: 'Tracks' }).click()
    await page.getByTestId('next-page').click()
    await expect(page.getByText('21–40')).toBeVisible()
    await expect(page.locator('.tlist__rank').first()).toHaveText('21')
  })

  test('community: user search leads to profile and compare', async ({ page }) => {
    await page.goto('/community')
    await expect(page.getByTestId('leaderboard').locator('li').first()).toBeVisible()
    await page.getByRole('combobox', { name: 'Search people' }).fill('Noor')
    await page.getByRole('option', { name: /Noor Haddad/ }).click()
    await expect(page.getByRole('heading', { level: 1, name: 'Noor Haddad' })).toBeVisible()
    await page.getByTestId('compare-cta').click()
    await expect(page.getByTestId('match-dial')).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Shared artists' })).toBeVisible()
  })

  test('story player: keyboard, clicks, pause and close', async ({ page }) => {
    await page.goto('/')
    await page.getByTestId('rewind-cta').click()
    const story = page.getByTestId('story')
    await expect(story).toBeVisible()
    await expect(story).toHaveAttribute('data-kind', 'intro')

    await page.keyboard.press('ArrowRight')
    await expect(story).toHaveAttribute('data-index', '1')
    await page.keyboard.press('ArrowLeft')
    await expect(story).toHaveAttribute('data-index', '0')

    const box = (await story.boundingBox())!
    await page.mouse.click(box.width * 0.8, box.height / 2)
    await expect(story).toHaveAttribute('data-index', '1')
    await page.mouse.click(box.width * 0.8, box.height / 2)
    await expect(story).toHaveAttribute('data-index', '2')
    await expect(story).toHaveAttribute('data-kind', 'top_artist')
    await page.mouse.click(box.width * 0.1, box.height / 2)
    await expect(story).toHaveAttribute('data-index', '1')

    await page.keyboard.press('Space')
    await expect(story).toHaveClass(/is-paused/)
    await page.waitForTimeout(1200)
    await expect(story).toHaveAttribute('data-index', '1')
    await page.getByTestId('story-pause').click()
    await expect(story).not.toHaveClass(/is-paused/)

    await page.getByTestId('story-next').click()
    await page.getByTestId('story-next').click()
    await expect(story).toHaveAttribute('data-index', '3')
    await page.waitForTimeout(1500)
    await screenshot(page, 'story-slide')

    await page.keyboard.press('Escape')
    await expect(story).toBeHidden()
    await expect(page.getByTestId('key-figures')).toBeVisible()
  })

  test('story player: last 30 days, period picker and outro summary', async ({ page }) => {
    await page.goto('/rewind/recent')
    const story = page.getByTestId('story')
    await expect(story).toBeVisible()
    await expect(page.getByLabel('Choose a period')).toHaveValue('recent')
    for (let i = 0; i < 20; i++) {
      if ((await story.getAttribute('data-kind')) === 'outro') break
      await page.keyboard.press('ArrowRight')
    }
    await expect(story).toHaveAttribute('data-kind', 'outro')
    await expect(page.getByTestId('summary-card')).toContainText('Minutes listened')
    await page.waitForTimeout(1200)
    await screenshot(page, 'story-outro')
    await page.getByLabel('Choose a period').selectOption({ index: 1 })
    await expect(page).toHaveURL(/\/rewind\/20\d\d/)
    await expect(story).toHaveAttribute('data-kind', 'intro')
    await page.getByTestId('story-close').click()
    await expect(story).toBeHidden()
  })

  test('playlist wizard previews and creates a playlist', async ({ page }) => {
    await page.goto('/playlists')
    await expect(page.getByTestId('playlist-list').locator('li')).toHaveCount(2)
    await page.getByTestId('new-playlist').click()
    const wizard = page.getByTestId('playlist-wizard')
    await wizard.getByRole('radio', { name: /Blend with friends/ }).click()
    await page.getByTestId('wizard-next').click()
    await expect(page.getByTestId('wizard-preview')).toBeDisabled()
    await page.getByRole('combobox', { name: 'Search friends' }).fill('Fel')
    await page.getByRole('option', { name: /Felix Brandt/ }).click()
    await wizard.getByRole('radio', { name: '6 months' }).click()
    await wizard.getByRole('radio', { name: 'Monthly' }).click()
    await expect(page.getByTestId('playlist-name')).toHaveValue('Blend with Felix')
    await page.getByTestId('wizard-preview').click()
    await expect(page.getByTestId('playlist-preview').locator('li').first()).toBeVisible()
    await screenshot(page, 'playlist-preview')
    await page.getByTestId('wizard-create').click()
    await expect(page.getByRole('status').filter({ hasText: 'is ready' })).toBeVisible()
    await expect(page.getByTestId('playlist-list').locator('li')).toHaveCount(3)
    await expect(page.getByTestId('playlist-list').locator('li').first()).toContainText(
      'Blend with Felix',
    )
  })

  test('settings: toggles, theme, export and delete confirmation', async ({ page }) => {
    await page.goto('/settings')
    const weekly = page.getByRole('switch', { name: 'Weekly report' })
    await expect(weekly).toHaveAttribute('aria-checked', 'true')
    await weekly.click()
    await expect(weekly).toHaveAttribute('aria-checked', 'false')
    const monthly = page.getByRole('switch', { name: 'Monthly report' })
    await monthly.click()
    await expect(monthly).toHaveAttribute('aria-checked', 'true')
    const pub = page.getByRole('switch', { name: 'Public profile' })
    await pub.click()
    await expect(pub).toHaveAttribute('aria-checked', 'false')

    await page.getByTestId('theme-select').getByRole('radio', { name: 'Light' }).click()
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
    expect(await page.evaluate(() => localStorage.getItem('rewind.theme'))).toBe('light')

    await page.getByTestId('export').click()
    await expect(page.getByRole('status').filter({ hasText: 'Export queued' })).toBeVisible()

    await page.getByTestId('delete-account').click()
    const dialog = page.getByRole('dialog', { name: 'Delete your account?' })
    await expect(dialog).toBeVisible()
    await expect(page.getByTestId('confirm-delete')).toBeDisabled()
    await page.getByTestId('confirm-name').fill('Jamie Lark')
    await expect(page.getByTestId('confirm-delete')).toBeEnabled()
    await dialog.getByRole('button', { name: 'Keep my account' }).click()
    await expect(dialog).toBeHidden()

    await page.getByTestId('logout').click()
    await expect(page.getByTestId('login')).toBeVisible()
  })
})

test.describe('light theme', () => {
  test.beforeEach(async ({ page }) => loginWithToken(page, { theme: 'light' }))

  test('dashboard reads well in daylight', async ({ page }) => {
    await page.goto('/')
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
    await expect(page.getByTestId('key-figures')).toBeVisible()
    await page.getByTestId('theme-toggle').click()
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
    await page.getByTestId('theme-toggle').click()
    await page.waitForTimeout(1600)
    await screenshot(page, 'light-dashboard', true)
    await page.goto('/rhythm')
    await expect(page.getByTestId('streaks')).toBeVisible()
    await page.waitForTimeout(1200)
    await screenshot(page, 'light-rhythm', true)
  })
})
