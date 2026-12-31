import { existsSync } from 'node:fs'
import { defineConfig, devices } from '@playwright/test'

// Use the preinstalled Chromium when present (CI images without `playwright install`).
const localChromium = process.env.PW_CHROMIUM ?? '/opt/pw-browsers/chromium'
const launchOptions = existsSync(localChromium) ? { executablePath: localChromium } : {}
const PORT = 4173

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: [['list']],
  use: {
    baseURL: `http://localhost:${PORT}`,
    trace: 'off',
    launchOptions,
  },
  projects: [
    {
      name: 'desktop',
      testIgnore: /mobile\.spec/,
      use: { ...devices['Desktop Chrome'], viewport: { width: 1360, height: 900 }, launchOptions },
    },
    {
      name: 'mobile',
      testMatch: /mobile\.spec/,
      use: {
        viewport: { width: 400, height: 860 },
        hasTouch: true,
        isMobile: true,
        deviceScaleFactor: 2,
        launchOptions,
      },
    },
  ],
  webServer: {
    // `npm run test:e2e` builds the mock bundle first (VITE_MOCK=1 → dist-mock)
    command: `npx vite preview --outDir dist-mock --port ${PORT} --strictPort`,
    url: `http://localhost:${PORT}`,
    reuseExistingServer: !process.env.CI,
  },
})
