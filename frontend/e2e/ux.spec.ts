/** Regression tests for the UX review findings (docs/ux-review-*.md) and the import flow. */
import { expect, test, type Page } from '@playwright/test'
import { loginWithToken, screenshot } from './helpers'

test.beforeEach(async ({ page }) => loginWithToken(page))

async function openPausedStory(page: Page, path = '/rewind/recent') {
  await page.goto(path)
  const story = page.getByTestId('story')
  await expect(story).toHaveAttribute('data-index', '0')
  await page.getByTestId('story-pause').click()
  await expect(story).toHaveClass(/is-paused/)
  return story
}

/** Box of the visible slide content vs header and footer controls. */
async function layoutBoxes(page: Page) {
  return page.evaluate(() => {
    const r = (sel: string) => document.querySelector(sel)!.getBoundingClientRect()
    const wrap = r('[data-testid=story-stage] .s-wrap')
    return {
      top: r('[data-testid=story-top]').bottom,
      foot: r('[data-testid=story-foot]').top,
      wrapTop: wrap.top,
      wrapBottom: wrap.bottom,
      vh: window.innerHeight,
    }
  })
}

test.describe('story player', () => {
  test('pausing keeps later slides visible (entrance animations still run)', async ({ page }) => {
    const story = await openPausedStory(page)
    for (let i = 1; i <= 4; i++) {
      await page.keyboard.press('ArrowRight')
      await expect(story).toHaveAttribute('data-index', String(i))
    }
    await expect(story).toHaveClass(/is-paused/)
    const title = page.locator('[data-testid=story-stage] .s-title').first()
    await expect(title).toBeVisible()
    await expect
      .poll(() => title.evaluate((el) => Number(getComputedStyle(el).opacity)), { timeout: 3000 })
      .toBe(1)
  })

  for (const vp of [
    { name: 'phone 390x664', width: 390, height: 664 },
    { name: 'landscape 844x390', width: 844, height: 390 },
  ]) {
    test(`controls never overlap slide content at ${vp.name}`, async ({ page }) => {
      await page.setViewportSize({ width: vp.width, height: vp.height })
      const story = await openPausedStory(page, '/rewind/2026')
      const count = await page.locator('.progress__seg').count()
      for (let i = 0; i < count; i++) {
        await expect(story).toHaveAttribute('data-index', String(i))
        await page.waitForTimeout(450) // slide transition + fit measurement
        const b = await layoutBoxes(page)
        const kind = await story.getAttribute('data-kind')
        expect(b.wrapTop, `${kind}: content below the header`).toBeGreaterThanOrEqual(b.top - 1)
        expect(b.wrapBottom, `${kind}: content above the controls`).toBeLessThanOrEqual(b.foot + 1)
        if (i < count - 1) await page.keyboard.press('ArrowRight')
      }
      await expect(story).toHaveAttribute('data-kind', 'outro')
      await expect(page.getByTestId('copy-summary')).toBeInViewport({ ratio: 0.99 })
      // next on the last slide does not close the story
      await page.keyboard.press('ArrowRight')
      await expect(story).toBeVisible()
    })
  }

  test('top songs slide leads with listening time', async ({ page }) => {
    const story = await openPausedStory(page, '/rewind/2026')
    for (let i = 0; i < 12; i++) {
      if ((await story.getAttribute('data-kind')) === 'top_tracks') break
      await page.keyboard.press('ArrowRight')
    }
    const meta = page.locator('[data-testid=story-stage] li').first()
    await expect(meta.locator('strong')).toHaveText(/\d+ (h|min)/)
    await expect(meta).toContainText(/plays?\b/)
  })

  test('closing returns focus to the button that opened it', async ({ page }) => {
    await page.goto('/')
    const opener = page.getByTestId('hero-rewind')
    await opener.focus()
    await page.keyboard.press('Enter')
    await expect(page.getByTestId('story')).toBeVisible()
    await expect(page).toHaveTitle(/Rewind/)
    await page.keyboard.press('Escape')
    await expect(page.getByTestId('story')).toBeHidden()
    await expect(opener).toBeFocused()
  })
})

test.describe('states', () => {
  test('an empty period says so, without the onboarding line', async ({ page }) => {
    await page.addInitScript(() =>
      localStorage.setItem(
        'rewind.period',
        JSON.stringify({ key: 'custom', customFrom: '2001-01-01', customTo: '2001-12-31' }),
      ),
    )
    await page.goto('/')
    await expect(page.getByText('No plays in this period')).toHaveCount(1)
    await expect(page.getByText(/Your history starts on/)).toBeVisible()
    await expect(page.getByText(/first plays arrive/)).toHaveCount(0)
  })

  test('an unreachable API shows one page-level error with one retry', async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem('rewind.mock.fail', '500'))
    await page.goto('/')
    await expect(page.getByTestId('outage')).toBeVisible({ timeout: 15_000 })
    await expect(page.getByRole('button', { name: 'Try again' })).toHaveCount(1)
    await expect(page.getByTestId('section-unavailable').first()).toBeVisible()
  })

  test('unknown artist: not-found state without a retry button', async ({ page }) => {
    await page.goto('/artist/does-not-exist')
    await expect(page.getByTestId('not-found-state')).toContainText("isn't in your history")
    await expect(page.getByRole('button', { name: 'Try again' })).toHaveCount(0)
  })

  test('calendar weekday labels sit on their rows', async ({ page }) => {
    await page.goto('/rhythm')
    const labels = page.locator('[data-testid=cal-days] [data-row]')
    await expect(labels).toHaveCount(7)
    const week = page.locator('.cal__week').nth(10).locator('.cal__cell')
    for (const row of [0, 2, 4, 6]) {
      const l = (await labels.nth(row).boundingBox())!
      const c = (await week.nth(row).boundingBox())!
      expect(Math.abs(l.y + l.height / 2 - (c.y + c.height / 2))).toBeLessThan(2)
    }
  })
})

test.describe('full-history import', () => {
  const json = (name: string) => ({
    name,
    mimeType: 'application/json',
    buffer: Buffer.from(JSON.stringify([{ ts: '2019-05-01T12:03:44Z', ms_played: 200000 }])),
  })

  test('rejects wrong files, then uploads and shows progress and a summary', async ({ page }) => {
    await page.goto('/settings')
    await page.getByTestId('settings-import').click()
    await expect(
      page.getByRole('heading', { level: 1, name: /Import your full history/ }),
    ).toBeVisible()
    await expect(page.getByTestId('import-steps')).toContainText('Extended streaming history')

    const input = page.getByTestId('file-input')
    await input.setInputFiles({
      name: 'notes.txt',
      mimeType: 'text/plain',
      buffer: Buffer.from('hi'),
    })
    await expect(page.getByTestId('file-problem')).toContainText('not a .zip or .json')
    await expect(page.getByTestId('start-import')).toBeDisabled()
    await page.getByRole('button', { name: 'Remove notes.txt' }).click()

    await input.setInputFiles(json('Streaming_History_Audio_2016-2026_0.json'))
    await expect(page.getByTestId('file-list')).toContainText('Streaming_History_Audio')
    await page.getByTestId('start-import').click()

    await expect(page.getByTestId('import-progress')).toBeVisible()
    await expect(page.getByRole('progressbar', { name: 'Import progress' })).toBeVisible()
    await expect(page.getByTestId('import-stage')).toHaveText(/Matching tracks|Saving plays/, {
      timeout: 10_000,
    })
    await expect(page.getByTestId('import-done')).toBeVisible({ timeout: 15_000 })
    await expect(page.getByTestId('sum-imported')).toHaveText(/\d/)
    await expect(page.getByTestId('sum-range')).toContainText('2016')
    await expect(page.getByTestId('import-history').locator('li')).toHaveCount(1)
    await expect(page.getByRole('status').filter({ hasText: 'Import finished' })).toBeVisible()
    await page.evaluate(() => window.scrollTo(0, 0))
    await page.waitForTimeout(400)
    await screenshot(page, 'import', true)
  })

  test('a failing job shows the reason and lets you try again', async ({ page }) => {
    await page.goto('/import')
    await page.getByTestId('file-input').setInputFiles(json('broken.json'))
    await page.getByTestId('start-import').click()
    await expect(page.getByTestId('import-failed')).toContainText('could not be reached', {
      timeout: 15_000,
    })
    await page.getByRole('button', { name: 'Try another upload' }).click()
    await expect(page.getByTestId('dropzone')).toBeVisible()
  })
})
