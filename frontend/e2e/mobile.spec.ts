import { expect, test } from '@playwright/test'
import { expectNoHorizontalOverflow, loginWithToken, screenshot, VIEWS } from './helpers'

test.describe('mobile 400px', () => {
  test('landing has no sideways scroll', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByTestId('login')).toBeVisible()
    await expectNoHorizontalOverflow(page)
    await screenshot(page, 'mobile-landing')
  })

  test.describe('logged in', () => {
    test.beforeEach(async ({ page }) => loginWithToken(page))

    for (const view of VIEWS) {
      test(`no horizontal overflow on ${view.path}`, async ({ page }) => {
        await page.goto(view.path)
        await expect(page.getByRole('heading', { level: 1, name: view.heading })).toBeVisible()
        await page.waitForLoadState('networkidle')
        await page.waitForTimeout(400)
        await expectNoHorizontalOverflow(page)
      })
    }

    test('bottom tab bar navigates and dashboard screenshot', async ({ page }) => {
      await page.goto('/')
      const tabs = page.getByRole('navigation', { name: 'Main' }).last()
      await expect(tabs).toBeVisible()
      await page.waitForTimeout(1600)
      await screenshot(page, 'mobile-dashboard', true)
      await tabs.getByRole('link', { name: 'Rhythm' }).tap()
      await expect(page.getByRole('heading', { level: 1, name: 'Your rhythm' })).toBeVisible()
      await expectNoHorizontalOverflow(page)
      await screenshot(page, 'mobile-rhythm', true)
    })

    test('story player works with taps and swipe down', async ({ page }) => {
      await page.goto('/rewind/recent')
      const story = page.getByTestId('story')
      await expect(story).toHaveAttribute('data-index', '0')
      await page.touchscreen.tap(330, 450)
      await expect(story).toHaveAttribute('data-index', '1')
      await expectNoHorizontalOverflow(page)
      await page.waitForTimeout(1800)
      await screenshot(page, 'mobile-story')
      // swipe down closes (pointer events from a drag)
      await page.mouse.move(200, 300)
      await page.mouse.down()
      await page.mouse.move(200, 520, { steps: 5 })
      await page.mouse.up()
      await expect(story).toBeHidden()
    })
  })
})
